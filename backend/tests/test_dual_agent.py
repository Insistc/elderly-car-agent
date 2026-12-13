import asyncio
import json
import unittest
from unittest.mock import patch

import httpx

from app.main import create_app
from app.resident_agent import TOOL_NAME, drive_resident
from app.service import Service
from app.storage import Repository


def tool_call(name, arguments):
    return {'id': name, 'type': 'function', 'function': {'name': name, 'arguments': json.dumps(arguments)}}


class DualAgentTests(unittest.IsolatedAsyncioTestCase):
    async def test_shared_model_observes_bed_exit_and_resident_reacts_to_reminder(self):
        resident_at_bedside = asyncio.Event()
        resident_packets, care_packets = [], []

        class SharedModel:
            configured = True
            model = 'shared-test-model'

            async def complete(self, messages, tools, **kwargs):
                packet = json.loads(messages[1]['content'])
                names = [tool['function']['name'] for tool in tools]
                if TOOL_NAME in names:
                    resident_packets.append(packet)
                    if packet['room']['posture'] == 'lying':
                        action = 'rise'
                    elif packet['heard']:
                        if 'drink' in packet['available_actions'] and packet['body']['thirst'] > 50:
                            action = 'drink'
                        elif packet['body']['thirst'] > 50 and 'walk_to_water' in packet['available_actions']:
                            action = 'walk_to_water'
                        else:
                            action = 'follow_reminder'
                    else:
                        resident_at_bedside.set()
                        await asyncio.sleep(.15)  # Let the care response change this decision's inputs.
                        action = 'wait'
                    calls = [tool_call(TOOL_NAME, {'action': action})]
                else:
                    care_packets.append(packet)
                    await asyncio.wait_for(resident_at_bedside.wait(), 1)
                    evidence = {'reason': '观察到第三次离床且灯已关', 'evidence_ids': [packet['evidence_id']]}
                    calls = [tool_call('turn_on_light', evidence), tool_call('send_reminder', evidence),
                             tool_call('schedule_followup', {**evidence, 'seconds': 30})]
                return {'role': 'assistant', 'tool_calls': calls}, {'total_tokens': 25}

        app = create_app(':memory:')
        with patch('app.resident_agent.MIN_REQUEST_INTERVAL', 0):
            async with app.router.lifespan_context(app):
                app.state.model = SharedModel()
                transport = httpx.ASGITransport(app=app)
                async with httpx.AsyncClient(transport=transport, base_url='http://localhost') as client:
                    response = await client.post('/api/v1/runs', json={
                        'scenario_id': 'autonomous-night', 'mode': 'llm', 'resident_mode': 'llm', 'prior_wakes': 2,
                    })
                    response.raise_for_status()
                    path = f"/api/v1/runs/{response.json()['run_id']}"
                    for name, args in [('speed', {'value': 10}), ('start_demo', {})]:
                        (await client.post(f'{path}/commands', json={'request_id': name, 'name': name, **args})).raise_for_status()
                    async with asyncio.timeout(4):
                        while True:
                            snapshot = (await client.get(f'{path}/snapshot')).json()
                            if snapshot['session_status'] == 'completed':
                                break
                            await asyncio.sleep(.04)
                    events = (await client.get(f'{path}/trace')).json()['entries']
                    (await client.post(f'{path}/commands', json={'request_id': 'end', 'name': 'end_demo'})).raise_for_status()

        self.assertGreaterEqual(len(resident_packets), 3)
        self.assertTrue(care_packets)
        self.assertTrue(all('body' in packet and 'risk' not in packet and 'evidence_id' not in packet
                            for packet in resident_packets))
        self.assertTrue(all(not {'body', 'heard', 'available_actions', 'thirst', 'goal'} & packet.keys()
                            for packet in care_packets))
        self.assertFalse(resident_packets[1]['room']['light_on'])
        self.assertTrue(resident_packets[2]['room']['light_on'] and resident_packets[2]['heard'])
        self.assertEqual([event['output']['action'] for event in events if event['type'] == '老人决策'],
                         ['rise', 'walk_to_water', 'drink', 'follow_reminder'])
        self.assertEqual({event['output']['model'] for event in events if event['type'] in ('老人决策', '模型调用')},
                         {SharedModel.model})
        self.assertEqual((snapshot['feedback_source'], snapshot['risk']), ('simulated_reminder', 0))

    async def test_impossible_action_is_rejected_and_simulation_can_continue(self):
        class InvalidModel:
            configured = True
            model = 'invalid-model'

            async def complete(self, messages, tools, **kwargs):
                return {'tool_calls': [tool_call(TOOL_NAME, {'action': 'drink'})]}, {'total_tokens': 7}

        service = Service(Repository(':memory:'))
        self.addCleanup(service.close)
        run = service.create({'autonomous': True, 'resident_mode': 'llm', 'resident_seed': 1, 'initial_thirst': 100})
        run.command('start_demo')
        await drive_resident(run, InvalidModel())
        self.assertEqual(run.world.actor['state'], 'lying')
        self.assertEqual(run.resident_llm['status'], 'fallback')
        service.step(.05)
        self.assertEqual(run.world.actor['state'], 'rising')

    async def test_ending_the_run_rejects_a_late_resident_action(self):
        started, release = asyncio.Event(), asyncio.Event()

        class SlowModel:
            configured = True
            model = 'slow-model'

            async def complete(self, messages, tools, **kwargs):
                started.set()
                await release.wait()
                return {'tool_calls': [tool_call(TOOL_NAME, {'action': 'rise'})]}, {}

        service = Service(Repository(':memory:'))
        self.addCleanup(service.close)
        run = service.create({'autonomous': True, 'resident_mode': 'llm'})
        run.command('start_demo')
        decision = asyncio.create_task(drive_resident(run, SlowModel()))
        await asyncio.wait_for(started.wait(), 1)
        run.command('end_demo')
        release.set()
        await decision
        self.assertEqual(run.world.actor['state'], 'lying')
        self.assertFalse(any(event['type'] == '老人决策' for event in service.repo.traces(run.id)))
