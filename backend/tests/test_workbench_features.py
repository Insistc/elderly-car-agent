import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from app.main import create_app


class WorkbenchFeatureTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / 'features.sqlite3'
        self.app = create_app(self.path, auto_tick=False)
        self.client = self.enterContext(TestClient(self.app, base_url='http://localhost'))

    def test_custom_scene_drives_world_and_history_preserves_original_definition(self):
        draft = {'version': 1, 'title': '走动后延迟回床', 'options': {'history_counts': [1], 'auto_walk': True,
                 'reminder_delay_seconds': 20, 'prior_wakes': 0}}
        self.assertEqual(self.client.post('/api/v1/scenarios/validate', json={**draft, 'version': 2}).status_code, 422)
        saved = self.client.post('/api/v1/scenarios', json=draft)
        self.assertEqual(saved.status_code, 201)
        scene_id = saved.json()['id']
        run = self.client.post('/api/v1/runs', json={'scenario_id': scene_id}).json()
        commands = f"/api/v1/runs/{run['run_id']}/commands"
        self.assertEqual(self.client.post(commands, json={'request_id': 'rise', 'name': 'rise'}).status_code, 200)
        service = self.app.state.service
        for _ in range(160):
            service.step(.05)
        running = service.get(run['run_id']).snapshot()
        self.assertEqual(running['actor']['state'], 'walking')
        self.assertEqual(running['history']['nights'], 1)
        self.assertIsNone(running['history']['mean'])
        self.assertEqual(running['session_status'], 'waiting_feedback')
        for _ in range(640):
            service.step(.05)
        session = service.get(run['run_id']).snapshot()['session_id']
        self.assertEqual(self.client.put(f'/api/v1/scenarios/{scene_id}', json={**draft, 'title': '新名称'}).status_code, 200)
        self.assertEqual(self.client.delete(f'/api/v1/scenarios/{scene_id}').status_code, 200)
        records = self.client.get('/api/v1/history', params={'elder_id': 'E001', 'status': 'completed', 'scene': '延迟回床'}).json()
        self.assertEqual([item['id'] for item in records['items']], [session])
        record = self.client.get(f'/api/v1/history/{session}').json()
        self.assertEqual(record['scene']['title'], draft['title'])
        self.assertEqual(record['options']['reminder_delay_seconds'], 20)
        self.assertEqual((record['feedback_source'], record['risk']), ('simulated_reminder', 0))
        self.assertTrue(all(entry['session_id'] == session for entry in record['entries']))
        self.assertTrue(any(entry['type'] == '任务完成' for entry in record['entries']))

    def test_history_separates_completed_and_interrupted_sessions(self):
        run = self.client.post('/api/v1/runs', json={'scenario_id': 'unresponsive'}).json()
        base = f"/api/v1/runs/{run['run_id']}"
        self.client.post(f'{base}/commands', json={'request_id': 'rise', 'name': 'rise'})
        for _ in range(100):
            self.app.state.service.step(.05)
        self.client.post(f'{base}/reset', json={'request_id': str(uuid4()), 'scenario_id': 'normal'})
        self.assertEqual(self.client.get('/api/v1/history?status=completed').json()['total'], 0)
        records = self.client.get('/api/v1/history?status=interrupted').json()
        self.assertEqual(records['total'], 1)
        self.assertEqual(records['items'][0]['scene']['id'], 'unresponsive')
        self.assertEqual(self.client.get('/api/v1/history?elder_id=other').json()['total'], 0)

    def test_model_configuration_is_write_only_and_survives_restart(self):
        url = '/api/v1/model-settings'
        secret = 'local-test-key-not-real'
        body = {'base_url': 'https://model.example/v1', 'model': 'test-model', 'api_key': secret}
        with patch('app.main.public_model_address', new_callable=AsyncMock):
            saved = self.client.put(url, json=body)
            self.assertEqual(saved.status_code, 200)
            self.assertEqual(saved.json()['source'], 'custom')
            self.assertNotIn(secret, saved.text)
            self.assertEqual(self.client.put(url, json={**body, 'base_url': 'https://another.example/v1', 'api_key': ''}).status_code, 422)
        self.assertEqual(self.client.get('/api/v1/health').json()['model'], 'test-model')
        with TestClient(create_app(self.path, auto_tick=False), base_url='http://localhost') as restarted:
            config = restarted.get(url)
            self.assertEqual(config.json()['model'], 'test-model')
            self.assertNotIn(secret, config.text)
            self.assertEqual(restarted.delete(url).json()['source'], 'environment')

    def test_model_test_checks_tool_call_and_rejects_insecure_or_private_urls(self):
        url = '/api/v1/model-settings'
        body = {'base_url': 'https://model.example/v1', 'model': 'test-model', 'api_key': 'fake'}
        self.assertEqual(self.client.put(f'http://remote.example{url}', json=body).status_code, 403)
        self.assertEqual(self.client.put(url, json={**body, 'base_url': 'https://127.0.0.1/v1'}).status_code, 422)
        with patch('app.main.ModelClient.complete', new_callable=AsyncMock) as probe:
            probe.return_value = ({'content': 'OK'}, {})
            self.assertEqual(self.client.post(f'{url}/test', json=body).status_code, 422)
            probe.return_value = ({'tool_calls': [{'function': {'name': 'connection_probe'}}]}, {})
            self.assertTrue(self.client.post(f'{url}/test', json=body).json()['ok'])

    def test_existing_environment_endpoint_uses_same_transport_in_test_save_and_restore(self):
        url = '/api/v1/model-settings'
        base = 'https://model.example/compatible/v1'
        environment = {'LLM_BASE_URL': base, 'LLM_MODEL': 'environment-model', 'LLM_API_KEY': 'test-only'}
        body = {'base_url': base + '/', 'model': 'new-model'}
        response = httpx.Response(200, json={'choices': [{'message': {'tool_calls': [
            {'function': {'name': 'connection_probe'}}]}}]})
        with patch.dict(os.environ, environment), TestClient(create_app(':memory:'), base_url='http://localhost') as client:
            with patch('app.llm_client.httpx.AsyncClient') as transport:
                post = AsyncMock(return_value=response)
                transport.return_value.__aenter__.return_value.post = post
                self.assertTrue(client.post(f'{url}/test', json=body).json()['ok'])
                self.assertEqual(post.call_args.args[0], base + '/chat/completions')
                self.assertTrue(transport.call_args.kwargs['trust_env'])
            with patch('app.main.public_model_address', new_callable=AsyncMock) as validate:
                self.assertEqual(client.put(url, json=body).status_code, 200)
                validate.assert_not_awaited()
                changed = {**body, 'base_url': 'https://model.example/different/v1', 'api_key': 'new-test-only'}
                self.assertEqual(client.put(url, json=changed).status_code, 200)
                validate.assert_awaited_once()
            self.assertEqual(client.delete(url).json()['model'], environment['LLM_MODEL'])
