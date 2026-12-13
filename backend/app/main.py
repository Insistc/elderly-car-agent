import asyncio
import os
import time
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Literal
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .service import Service
from .storage import Repository
from .llm_client import ModelClient, ModelError, compatible_url, public_model_address
from .llm_agent import drive
from .resident_agent import drive_resident, resident_ready
from .scenarios import BUILT_INS, SceneConditions, SceneDefinition
from .elders import BUILT_IN_ELDER_MAP, DEFAULT_ELDER_ID, ElderDefinition
from .floorplan import APARTMENT


class Options(SceneConditions):
    mode: Literal['rule', 'llm'] = 'rule'
    resident_mode: Literal['utility', 'llm'] = 'utility'
    layout_id: Literal['bedroom', 'apartment-v1'] = 'bedroom'
    elder_id: str = Field(default=DEFAULT_ELDER_ID, max_length=40)
    scenario_id: str | None = Field(default=None, max_length=80)


class ModelSettings(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    base_url: str = Field(min_length=1, max_length=500)
    model: str = Field(min_length=1, max_length=160)
    api_key: str = Field(default='', max_length=4096, pattern=r'^[!-~]*$')
    disable_thinking: bool = False


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: str = Field(min_length=1, max_length=100)
    name: Literal["rise", "walk", "stop", "return", "pause", "resume", "speed", 'retry_llm', 'use_rules', 'start_demo', 'end_demo']
    value: Literal[1, 10] | None = None


class Reset(Options):
    request_id: str = Field(min_length=1, max_length=100)


def create_app(db_path=None, *, auto_tick=True):
    path = db_path or os.environ.get("ELDERLY_DB_PATH") or Path(__file__).resolve().parents[1] / "data" / "care.sqlite3"

    @asynccontextmanager
    async def lifespan(app):
        service = Service(Repository(path))
        app.state.service = service
        app.state.model = ModelClient(service.repo.model_settings())
        model_tasks = {}

        def schedule(run, worker, ready, generation, *, cancel_stale):
            key = (run.id, worker)
            existing, previous_generation = model_tasks.get(key, (None, None))
            if existing and not existing.done():
                if cancel_stale and generation != previous_generation and not existing.cancelling():
                    existing.cancel()
                return
            model_tasks.pop(key, None)
            if ready:
                model_tasks[key] = (asyncio.create_task(worker(run, app.state.model)), generation)

        async def loop():
            last = time.monotonic()
            while True:
                await asyncio.sleep(.05)
                now = time.monotonic()
                # Bound catch-up after machine sleep. Clock is simulation time, not wall time.
                service.step(min(now - last, .5))
                for run in list(service.runs.values()):
                    care_ready = run.is_llm and run.llm.get('pending') and not run.world.paused and not run.retired
                    schedule(run, drive, care_ready, run.llm_generation, cancel_stale=run.world.autonomous)
                    schedule(run, drive_resident, resident_ready(run), run.resident_generation, cancel_stale=True)
                last = now

        task = asyncio.create_task(loop()) if auto_tick else None
        try:
            yield
        finally:
            if task:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task
            tasks = [pending for pending, _ in model_tasks.values()]
            for pending in tasks:
                pending.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)
            service.close()

    app = FastAPI(title="老人夜间看护仿真后端", version="0.3.0", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        fields = ['.'.join(str(part) for part in error['loc'][1:]) for error in exc.errors()]
        if request.url.path.startswith('/api/v1/model-settings'):
            message = '模型配置格式不正确，请检查 API 根地址、模型名和 API Key'
        else:
            messages = [f'{field or "请求"}：{error["msg"]}' for field, error in zip(fields, exc.errors())]
            message = '；'.join(messages)
        return JSONResponse(status_code=422, content={'detail': {'message': message}})

    def repo():
        return app.state.service.repo

    def missing(message):
        return HTTPException(404, detail={'message': message})

    def resolve_options(options):
        supplied = options.model_dump(exclude_unset=True, exclude={'scenario_id', 'request_id'})
        result = options.model_dump(exclude={'scenario_id', 'request_id'})
        elder = repo().elder(result.get('elder_id') or DEFAULT_ELDER_ID)
        if not elder:
            raise missing('老人档案不存在，请重新选择')
        if options.scenario_id:
            scene = BUILT_INS.get(options.scenario_id) or repo().scene(options.scenario_id)
            if not scene:
                raise missing('场景不存在，请重新选择')
            result.update(scene['options'])
            result.update(supplied)
            result['scene'] = {key: scene[key] for key in ('id', 'title', 'description')}
        if 'dark_caution' not in supplied:
            result['dark_caution'] = elder['dark_caution']
        if 'reminder_sensitivity' not in supplied:
            result['reminder_sensitivity'] = elder['reminder_sensitivity']
        if 'vary_initial_needs' not in supplied and {'initial_thirst', 'initial_fatigue', 'initial_bathroom_need'} & supplied.keys():
            result['vary_initial_needs'] = False
        if result['resident_mode'] == 'llm' and not result['autonomous']:
            raise ValueError('老人模型只适用于自主活动场景')
        return result

    def model_view():
        model = app.state.model
        try:
            base = compatible_url(model.base) if model.base else ''
        except (ValueError, httpx.InvalidURL):
            base = ''
        return {'source': 'custom' if model.custom else 'environment', 'base_url': base, 'model': model.model,
                'has_key': bool(model.key), 'configured': model.configured, 'disable_thinking': model.disable_thinking}

    def require_secure_settings(request):
        secure = request.url.scheme == 'https' or request.headers.get('x-forwarded-proto') == 'https'
        if request.headers.get('sec-fetch-site') == 'cross-site' or (
                not secure and request.url.hostname not in ('localhost', '127.0.0.1', '::1')):
            raise HTTPException(403, detail={'message': '请通过 HTTPS 或本机地址配置模型'})

    def model_config(body):
        try:
            base = compatible_url(body.base_url)
        except (ValueError, httpx.InvalidURL):
            raise HTTPException(422, detail={'message': '请填写 HTTPS API 根地址，例如 https://provider.example/v1'}) from None
        current = app.state.model
        key = body.api_key or (current.key if base == current.base else '')
        if not key:
            raise HTTPException(422, detail={'message': '请填写 API Key，切换 API 地址时需要重新填写'})
        return {**body.model_dump(), 'base_url': base, 'api_key': key}

    def invoke(fn):
        try:
            return fn()
        except KeyError as exc:
            raise HTTPException(404, detail={"code": "NOT_FOUND", "message": "演示不存在"}) from exc
        except ValueError as exc:
            raise HTTPException(409, detail={"code": "STATE_CONFLICT", "message": str(exc)}) from exc

    @app.get("/api/v1/health")
    async def health():
        return {"status": "ok", "version": "0.3.0", 'llm_configured': app.state.model.configured, 'model': app.state.model.model}

    @app.get("/api/v1/layouts/apartment-v1")
    async def apartment_layout():
        return APARTMENT

    @app.post("/api/v1/runs")
    async def create(options: Options):
        return invoke(lambda: app.state.service.create(resolve_options(options)).snapshot())

    @app.get("/api/v1/runs/{run_id}/snapshot")
    async def snapshot(run_id: str):
        return invoke(lambda: app.state.service.get(run_id).snapshot())

    @app.get("/api/v1/runs/{run_id}/trace")
    async def trace(run_id: str, after_seq: int = Query(default=0, ge=0)):
        run = invoke(lambda: app.state.service.get(run_id))
        return {"run_id": run.id, "entries": app.state.service.repo.traces(run.id, after_seq), "last_seq": run.seq}

    @app.post("/api/v1/runs/{run_id}/commands")
    async def command(run_id: str, body: Command):
        return invoke(lambda: app.state.service.command(run_id, body.request_id, body.name, body.value).snapshot())

    @app.post("/api/v1/runs/{run_id}/reset")
    async def reset(run_id: str, body: Reset):
        supplied = body.model_dump(exclude_unset=True, exclude={'request_id'})
        return invoke(lambda: app.state.service.reset(run_id, body.request_id, supplied,
                                                      resolve=lambda: resolve_options(body)).snapshot())

    @app.get('/api/v1/scenarios')
    async def scenarios():
        return {'items': [*BUILT_INS.values(), *repo().scenes()]}

    @app.post('/api/v1/scenarios/validate')
    async def validate_scene(body: SceneDefinition):
        return body.model_dump()

    @app.post('/api/v1/scenarios', status_code=201)
    async def add_scene(body: SceneDefinition):
        scene = {'id': str(uuid4()), 'built_in': False, **body.model_dump()}
        repo().save_scene(scene)
        return scene

    @app.put('/api/v1/scenarios/{scene_id}')
    async def update_scene(scene_id: str, body: SceneDefinition):
        if not repo().scene(scene_id):
            raise missing('可编辑的场景不存在')
        scene = {'id': scene_id, 'built_in': False, **body.model_dump()}
        repo().save_scene(scene)
        return scene

    @app.delete('/api/v1/scenarios/{scene_id}')
    async def delete_scene(scene_id: str):
        if not repo().scene(scene_id):
            raise missing('可删除的场景不存在')
        repo().delete_scene(scene_id)
        return {'deleted': True}

    @app.get('/api/v1/elders')
    async def list_elders():
        return {'items': repo().elders()}

    @app.post('/api/v1/elders', status_code=201)
    async def create_elder(body: ElderDefinition):
        elder_id = f'E{uuid4().hex[:6].upper()}'
        profile = {'id': elder_id, 'built_in': False, **body.model_dump()}
        repo().save_elder(profile)
        return profile

    @app.put('/api/v1/elders/{elder_id}')
    async def update_elder(elder_id: str, body: ElderDefinition):
        existing = repo().elder(elder_id)
        if not existing:
            raise missing('老人档案不存在')
        profile = {'id': elder_id, 'built_in': bool(existing.get('built_in')), **body.model_dump()}
        repo().save_elder(profile)
        return profile

    @app.delete('/api/v1/elders/{elder_id}')
    async def delete_elder(elder_id: str):
        if elder_id in BUILT_IN_ELDER_MAP:
            raise HTTPException(409, detail={'message': '内置示例老人档案不可删除，可直接编辑资料'})
        if not repo().elder(elder_id):
            raise missing('老人档案不存在')
        repo().delete_elder(elder_id)
        return {'deleted': True}

    @app.get('/api/v1/care-logs')
    async def care_logs(
        elder_id: str | None = Query(default=None, max_length=40),
        date: str | None = Query(default=None, pattern=r'^\d{4}-\d{2}-\d{2}$'),
        start_time: str | None = Query(default=None, pattern=r'^\d{2}:\d{2}(:\d{2})?$'),
        end_time: str | None = Query(default=None, pattern=r'^\d{2}:\d{2}(:\d{2})?$'),
        level: Literal['L0', 'L1', 'L2', 'L3', 'alerts', 'active'] | None = None,
        limit: int = Query(default=50, ge=1, le=200),
        offset: int = Query(default=0, ge=0),
    ):
        return repo().care_logs(
            elder_id=elder_id, log_date=date, start_time=start_time, end_time=end_time,
            level=level, limit=limit, offset=offset,
        )

    @app.get('/api/v1/history')
    async def history(elder_id: str | None = Query(default=None, max_length=80),
                      scene: str | None = Query(default=None, max_length=80),
                      status: Literal['waiting_feedback', 'completed', 'needs_attention', 'interrupted'] | None = None,
                      date: str | None = Query(default=None, pattern=r'^\d{4}-\d{2}-\d{2}$'),
                      limit: int = Query(default=15, ge=1, le=50), offset: int = Query(default=0, ge=0)):
        return repo().history(elder_id, scene, status, limit, offset, date=date)

    @app.get('/api/v1/history/{session_id}')
    async def history_detail(session_id: str):
        record = repo().history_detail(session_id)
        if record is None:
            raise missing('干预记录不存在')
        return record

    @app.get('/api/v1/model-settings')
    async def get_model_settings(response: Response):
        response.headers['Cache-Control'] = 'no-store'
        return model_view()

    @app.put('/api/v1/model-settings')
    async def save_model_settings(request: Request, body: ModelSettings):
        require_secure_settings(request)
        settings = model_config(body)
        model = ModelClient(settings)
        try:
            if model.requires_public_address:
                await public_model_address(httpx.URL(model.base))
        except ModelError as exc:
            raise HTTPException(422, detail={'message': str(exc)}) from None
        repo().save_model_settings(settings)
        app.state.model = model
        return model_view()

    @app.delete('/api/v1/model-settings')
    async def restore_model_settings(request: Request):
        require_secure_settings(request)
        model = ModelClient()
        repo().save_model_settings(None)
        app.state.model = model
        return model_view()

    @app.post('/api/v1/model-settings/test')
    async def test_model_settings(request: Request, body: ModelSettings):
        require_secure_settings(request)
        settings = model_config(body)
        model = ModelClient(settings)
        tool = {'name': 'connection_probe', 'description': 'Return the connection test result.',
                'parameters': {'type': 'object', 'properties': {}}}
        try:
            message, _ = await model.complete([{'role': 'user', 'content': 'Call connection_probe with no arguments.'}],
                                               [{'type': 'function', 'function': tool}], timeout=12, max_tokens=256)
        except ModelError as exc:
            raise HTTPException(502, detail={'message': str(exc)}) from None
        calls = message.get('tool_calls')
        if not isinstance(calls, list) or not any(isinstance(call, dict) and isinstance(call.get('function'), dict)
                                                 and call['function'].get('name') == tool['name'] for call in calls):
            raise HTTPException(422, detail={'message': '模型已响应，但没有返回测试工具调用，请检查模型的工具调用支持'})
        return {'ok': True, 'model': model.model}

    return app


app = create_app()
