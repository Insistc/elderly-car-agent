from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


class SceneConditions(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    response: Literal['respond', 'ignore'] = 'respond'
    light: bool = False
    fail_light: bool = False
    prior_wakes: int = Field(default=2, ge=0, le=6)
    history_counts: list[Annotated[int, Field(ge=0, le=10)]] = Field(
        default_factory=lambda: [1] * 7, max_length=7)
    self_return: bool = False
    self_return_seconds: int = Field(default=12, ge=2, le=600)
    auto_walk: bool | None = None
    reminder_delay_seconds: int = Field(default=2, ge=1, le=600)
    autonomous: bool = False
    vary_initial_needs: bool = False
    initial_thirst: int = Field(default=66, ge=0, le=100)
    initial_fatigue: int = Field(default=40, ge=0, le=100)
    initial_bathroom_need: int | None = Field(default=None, ge=0, le=100)
    dark_caution: int = Field(default=75, ge=0, le=100)
    reminder_sensitivity: int = Field(default=45, ge=0, le=100)
    resident_seed: int | None = Field(default=None, ge=0, le=2**31 - 1)


class SceneDefinition(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    version: Literal[1] = 1
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    description: str = Field(default='', max_length=500)
    options: SceneConditions


def preset(scene_id, title, description, **conditions):
    definition = SceneDefinition(title=title, description=description, options=SceneConditions(**conditions))
    return {'id': scene_id, 'built_in': True, **definition.model_dump()}


BUILT_INS = {scene['id']: scene for scene in (
    preset('autonomous-night', '自主起夜 · 持续监护', '老人根据当前需求、照明和提醒选择目的地，也能在途中停下、改道或回床。护理根据实际观察持续判断。',
           autonomous=True, vary_initial_needs=True, prior_wakes=0),
    preset('normal', '正常起夜 · 自主回床', '首次起夜，灯已开。老人走动后自行回床。',
           prior_wakes=0, light=True, self_return=True),
    preset('remind', '频繁离床 · 需要提醒', '第三次起床，房间较暗。老人收到提醒后回床。'),
    preset('unresponsive', '持续离床 · 提醒无效', '老人走到门口后仍未回床，可用 10× 观察超时升级。',
           response='ignore', auto_walk=True),
    preset('delayed', '延迟响应 · 先走向门口', '老人离床后会走动，收到提醒后约 90 个模拟秒才开始回床。',
           auto_walk=True, reminder_delay_seconds=90),
    preset('sparse-history', '初入住 · 历史不足', '只有一夜记录，测试历史不足时的评分和护理选择。',
           prior_wakes=1, light=True, history_counts=[1]),
    preset('light-failure', '设备故障 · 开灯失败', '暗处离床时模拟灯具故障，观察 Agent 如何记录失败。', fail_light=True),
)}
