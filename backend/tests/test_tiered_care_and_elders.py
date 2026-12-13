import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.llm_agent import ToolSession
from app.main import create_app
from app.resident_agent import TOOL_NAME, drive_resident
from app.service import Service
from app.storage import Repository


class TieredCareAndEldersTests(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / 'care_v4.sqlite3'
        self.app = create_app(self.path, auto_tick=False)
        self.client = self.enterContext(TestClient(self.app, base_url='http://localhost'))

    def test_elder_profiles_crud_and_binding(self):
        listed = self.client.get('/api/v1/elders')
        self.assertEqual(listed.status_code, 200)
        ids = [item['id'] for item in listed.json()['items']]
        self.assertEqual(ids[:3], ['E001', 'E002', 'E003'])

        # Built-in cannot be deleted
        self.assertEqual(self.client.delete('/api/v1/elders/E001').status_code, 409)

        # Create, update, delete custom elder
        draft = {
            'name': '赵大爷', 'age': 80, 'gender': '男', 'room_no': '310 室',
            'health_tags': ['起夜喝水', '轻度眩晕'],
            'personality': '夜里醒来喜欢慢悠悠去厨房喝水。',
            'care_notes': '起身时优先开启卧室和走廊灯光。',
            'emergency_contact': '赵敏 · 135****1122',
            'dark_caution': 85, 'reminder_sensitivity': 70, 'wandering_risk': False,
        }
        created = self.client.post('/api/v1/elders', json=draft)
        self.assertEqual(created.status_code, 201)
        eid = created.json()['id']

        updated = self.client.put(f'/api/v1/elders/{eid}', json={**draft, 'age': 81})
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.json()['age'], 81)

        run = self.client.post('/api/v1/runs', json={'layout_id': 'apartment-v1', 'elder_id': eid, 'autonomous': True})
        self.assertEqual(run.status_code, 200)
        snap = run.json()
        self.assertEqual(snap['elder_id'], eid)
        self.assertEqual(snap['elder_name'], '赵大爷')
        self.assertEqual(snap['options']['dark_caution'], 85)

        self.assertEqual(self.client.delete(f'/api/v1/elders/{eid}').status_code, 200)

    def test_two_minute_routine_heartbeat_and_date_time_range_query(self):
        # Create a run anchored on a specific date for deterministic query testing
        service = self.app.state.service
        run = service.create({
            'layout_id': 'apartment-v1', 'elder_id': 'E002', 'anchor_date': '2026-10-01',
            'autonomous': False, 'response': 'ignore', 'light': False,
        })
        run.world.started = True
        run.last_care_log_at = 0.0

        # Quiet in bed for 245 simulated seconds -> should emit two L0 heartbeats (at ~120s and ~240s)
        for _ in range(245 * 20):
            run.advance(.05)
        run.persist()
        run.repo.commit()

        l0 = self.client.get('/api/v1/care-logs', params={
            'elder_id': 'E002', 'date': '2026-10-01', 'start_time': '23:45', 'end_time': '23:55', 'level': 'L0',
        }).json()
        self.assertEqual(l0['total'], 2)
        self.assertTrue(all(item['trigger_type'] == 'routine_heartbeat' for item in l0['items']))

        # Now elder rises and walks to entry front door -> triggers L2/L3 instant records
        run.command('rise')
        for _ in range(100):
            run.advance(.05)
        run.command('walk')
        for _ in range(900):
            if run.world.current_room == 'entry' and run.world.actor['state'] == 'standing':
                break
            run.advance(.05)
        run.persist()
        run.repo.commit()

        # Overnight query 23:45 -> 01:00 crosses midnight smoothly
        overnight = self.client.get('/api/v1/care-logs', params={
            'elder_id': 'E002', 'date': '2026-10-01', 'start_time': '23:45', 'end_time': '01:00',
        }).json()
        self.assertGreaterEqual(overnight['stats']['L0'], 2)
        self.assertGreaterEqual(overnight['stats']['L2'] + overnight['stats']['L3'], 2)

        alerts = self.client.get('/api/v1/care-logs', params={
            'elder_id': 'E002', 'date': '2026-10-01', 'start_time': '23:45', 'end_time': '01:00', 'level': 'alerts',
        }).json()
        self.assertTrue(all(item['level'] in ('L2', 'L3') for item in alerts['items']))
        self.assertTrue(any('入户门' in item['summary'] or '玄关' in item['summary'] for item in alerts['items']))


class DualAgentSpeechAndThoughtTests(unittest.IsolatedAsyncioTestCase):
    async def test_custom_speech_reaches_resident_and_thought_stays_isolated(self):
        service = Service(Repository(':memory:'))
        self.addCleanup(service.close)
        run = service.create({
            'layout_id': 'apartment-v1', 'elder_id': 'E002', 'mode': 'llm',
            'resident_mode': 'llm', 'autonomous': True, 'light': False, 'prior_wakes': 2,
        })
        run.command('start_demo')

        heard_history = []

        class ThoughtfulResident:
            configured = True
            model = 'resident-test'

            async def complete(self, messages, tools, **_):
                packet = json.loads(messages[1]['content'])
                heard_history.append((messages[0]['content'], packet))
                if packet['room']['posture'] == 'lying':
                    args = {'action': 'rise', 'thought': '睡不着，想起来看看客厅'}
                else:
                    args = {'action': 'follow_reminder', 'thought': '听到说外面天黑，我还是回床吧'}
                return {'tool_calls': [{'function': {'name': TOOL_NAME, 'arguments': json.dumps(args)}}]}, {'total_tokens': 10}

        with patch('app.resident_agent.MIN_REQUEST_INTERVAL', 0):
            await drive_resident(run, ThoughtfulResident())
            self.assertIn('李桂兰', heard_history[0][0])
            for _ in range(90):
                run.advance(.05)

            # Care Agent sends customized speech reminder & care_note
            turn = ToolSession(run)
            packet = turn.prepare()
            self.assertEqual(packet['elder']['name'], '李桂兰')
            self.assertNotIn('thought', packet)
            self.assertNotIn('body', packet)

            custom_speech = '李奶奶，卧室灯已经打开了，夜深了注意防滑早点休息'
            res = turn.invoke('send_reminder', {
                'evidence_ids': [packet['evidence_id']],
                'purpose': 'initial',
                'speech': custom_speech,
                'care_note': '防走失高关注老人频繁离床，优先温和安抚劝返',
            })
            self.assertEqual(res['status'], 'succeeded')
            self.assertEqual(res['speech'], custom_speech)

            # Resident hears the exact customized speech and remembers prior action
            run.resident_request_after = 0
            run.world.resident.next_decision = run.world.time
            await drive_resident(run, ThoughtfulResident())
            self.assertEqual(heard_history[-1][1]['heard'], custom_speech)
            self.assertTrue(heard_history[-1][1].get('recent_memory'))
            self.assertEqual(run.resident_llm['thought'], '听到说外面天黑，我还是回床吧')
