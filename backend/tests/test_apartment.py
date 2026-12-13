import tempfile
import unittest
from json import dumps
from math import hypot
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from app.floorplan import APARTMENT
from app.llm_agent import ToolSession, available_tools
from app.main import create_app
from app.observation import observe
from app.resident_agent import TOOL_NAME, drive_resident
from app.service import Service
from app.simulation import World
from app.storage import Repository


LAYOUT = 'apartment-v1'


def distance_to_segment(x, z, start, end):
    dx, dz = end[0] - start[0], end[1] - start[1]
    along = ((x - start[0]) * dx + (z - start[1]) * dz) / (dx * dx + dz * dz)
    along = min(1, max(0, along))
    return hypot(x - start[0] - dx * along, z - start[1] - dz * along)


class ApartmentNavigationTests(unittest.TestCase):
    def walk_until(self, world, condition, observations):
        for _ in range(1200):
            if condition():
                return
            previous = world.actor.copy()
            world.advance(.05)
            observations.extend(observe(previous, world.actor, layout_id=LAYOUT))
            if world.actor['state'] in ('walking', 'returning'):
                x, z = world.actor['x'], world.actor['z']
                min_x, min_z, max_x, max_z = APARTMENT['bounds']
                self.assertTrue(min_x < x < max_x and min_z < z < max_z)
                clearance = min(distance_to_segment(x, z, wall['from'], wall['to']) for wall in APARTMENT['walls'])
                self.assertGreater(clearance, .19, f'path clips a wall at {(x, z)}')
        self.fail(f'path stalled in {world.current_room}: {world.actor}')

    def test_replan_during_walk_and_return_through_room_openings(self):
        world = World(layout_id=LAYOUT, autonomous=True, resident_mode='llm', resident_seed=4)
        initial_pose = world.actor.copy()
        observations = []
        world.rise()
        self.walk_until(world, lambda: world.actor['state'] == 'standing', observations)
        world.go_to_object('water')
        self.walk_until(world, lambda: world.current_room == 'kitchen', observations)
        self.assertEqual(world.actor['state'], 'walking')

        world.go_to_object('toilet')
        self.walk_until(world, lambda: world.actor['state'] == 'standing', observations)
        self.assertEqual(world.current_room, 'bathroom')
        world.resident.begin_activity(world, 'toilet')
        self.assertEqual(world.actor['state'], 'using_bathroom')
        self.walk_until(world, lambda: world.actor['state'] == 'standing', observations)

        world.go_to_object('water')
        self.walk_until(world, lambda: world.actor['state'] == 'standing', observations)
        self.assertEqual(world.current_room, 'kitchen')
        for axis, value in APARTMENT['objects']['water']['access'].items():
            self.assertAlmostEqual(world.actor[axis], value)

        world.return_to_bed(source='spontaneous')
        self.walk_until(world, lambda: world.actor['state'] == 'lying', observations)
        self.assertEqual(world.actor, initial_pose)
        self.assertEqual(
            [event['room'] for event in observations if event['behavior'] == 'room_entered'],
            ['hall', 'kitchen', 'hall', 'bathroom', 'hall', 'kitchen', 'hall', 'bedroom'],
        )
        self.assertNotIn('doorway_arrival', [event['behavior'] for event in observations])
        self.assertEqual(observations[-1]['behavior'], 'returned_to_bed')


class ApartmentApiTests(unittest.TestCase):
    def test_layout_and_lighting_follow_the_resident_room(self):
        app = create_app(':memory:', auto_tick=False)
        with TestClient(app) as client:
            layout = client.get(f'/api/v1/layouts/{LAYOUT}')
            self.assertEqual(layout.status_code, 200)
            self.assertEqual(layout.json(), APARTMENT)
            response = client.post('/api/v1/runs', json={'layout_id': LAYOUT, 'light': False, 'response': 'ignore'})
            self.assertEqual(response.status_code, 200)
            snapshot = response.json()
            self.assertEqual(snapshot['layout_id'], LAYOUT)
            self.assertFalse(snapshot['lights']['bedroom'])
            self.assertFalse(snapshot['lights']['hall'])
            run_id = snapshot['run_id']
            path = f'/api/v1/runs/{run_id}'
            run = app.state.service.get(run_id)

            response = client.post(f'{path}/commands', json={'request_id': str(uuid4()), 'name': 'rise'})
            self.assertEqual(response.status_code, 200)
            for _ in range(100):
                run.advance(.05)
            self.assertTrue(run.world.lights['bedroom'])
            self.assertFalse(run.world.lights['hall'])

            response = client.post(f'{path}/commands', json={'request_id': str(uuid4()), 'name': 'walk'})
            self.assertEqual(response.status_code, 200)
            for _ in range(800):
                if run.world.current_room == 'hall':
                    break
                run.advance(.05)
            self.assertEqual(run.world.current_room, 'hall')
            snapshot = client.get(f'{path}/snapshot').json()
            self.assertEqual(snapshot['current_room'], 'hall')
            self.assertTrue(snapshot['area_light'])
            self.assertTrue(snapshot['lights']['hall'])
            self.assertFalse(snapshot['lights']['kitchen'])
            trace = client.get(f'{path}/trace').json()['entries']
            light_actions = [
                event for event in trace
                if event['type'] == '工具成功' and event['output']['action']['tool'] == 'turn_on_light'
            ]
            self.assertEqual([event['output']['action']['room'] for event in light_actions], ['bedroom', 'hall'])
            self.assertEqual(light_actions[1]['output']['result']['room_label'], '走廊')
            hall = next(event for event in trace if (event['output'] or {}).get('room') == 'hall'
                        and (event['output'] or {}).get('behavior') == 'room_entered')
            self.assertLess(light_actions[0]['id'], hall['id'])
            self.assertLess(hall['id'], light_actions[1]['id'])

    def test_saved_run_without_layout_fields_restores_in_legacy_bedroom(self):
        with tempfile.TemporaryDirectory() as directory:
            database = Path(directory) / 'care.sqlite3'
            service = Service(Repository(database))
            run = service.create({'mode': 'llm', 'resident_mode': 'llm', 'autonomous': True})
            run_id = run.id
            original_pose = run.world.actor.copy()
            service.close()
            repo = Repository(database)
            try:
                checkpoint = repo.load(run_id)
                for group in ('world', 'initial_options'):
                    checkpoint[group].pop('layout_id', None)
                    checkpoint[group].pop('lights', None)
                repo.save(checkpoint)
                repo.commit()
            finally:
                repo.close()

            with TestClient(create_app(database, auto_tick=False)) as client:
                snapshot = client.get(f'/api/v1/runs/{run_id}/snapshot').json()
            self.assertEqual(snapshot['layout_id'], 'bedroom')
            self.assertEqual(snapshot['actor'], original_pose)
            self.assertEqual(snapshot['options']['resident_mode'], 'llm')
            self.assertEqual(snapshot['effective_mode'], 'llm')

    def test_late_care_action_cannot_light_a_different_room(self):
        service = Service(Repository(':memory:'))
        self.addCleanup(service.close)
        run = service.create({
            'layout_id': LAYOUT, 'mode': 'llm', 'resident_mode': 'llm',
            'autonomous': True, 'light': False,
        })
        run.world.rise()
        for _ in range(80):
            run.advance(.05)
        bedroom_turn = ToolSession(run)
        bedroom_evidence = bedroom_turn.prepare()
        self.assertEqual(bedroom_evidence['room'], '卧室')
        original_generation = run.llm_generation

        run.world.go_to_object('water')
        for _ in range(800):
            if run.world.current_room == 'hall':
                break
            run.advance(.05)
        self.assertEqual(run.world.current_room, 'hall')
        self.assertGreater(run.llm_generation, original_generation)

        stale = bedroom_turn.invoke('turn_on_light', {
            'evidence_ids': [bedroom_evidence['evidence_id']],
        })
        self.assertIn('error', stale)
        self.assertFalse(run.world.lights['bedroom'])
        self.assertFalse(run.world.lights['hall'])

        hall_turn = ToolSession(run)
        hall_evidence = hall_turn.prepare()
        self.assertEqual(hall_evidence['room'], '走廊')
        result = hall_turn.invoke('turn_on_light', {
            'reason': '老人下一步将去厨房', 'evidence_ids': [hall_evidence['evidence_id']],
        })
        self.assertEqual((result['status'], result['room']), ('succeeded', 'hall'))
        self.assertTrue(run.world.lights['hall'])
        self.assertFalse(run.world.lights['bedroom'])
        self.assertNotIn('下一步', run.llm['decision']['reason'])
        self.assertIn('核查时老人在走廊', run.llm['decision']['reason'])
        for tool in available_tools(run):
            self.assertNotIn('reason', tool['function']['parameters'].get('properties', {}))

    def test_continued_standing_is_observed_once_and_wakes_care(self):
        service = Service(Repository(':memory:'))
        self.addCleanup(service.close)
        run = service.create({'layout_id': LAYOUT, 'mode': 'llm', 'resident_mode': 'llm', 'autonomous': True})
        run.world.rise()
        for _ in range(600):
            run.advance(.05)
        events = [event['output'] for event in run.repo.traces(run.id)
                  if (event['output'] or {}).get('behavior') == 'standing_still']
        self.assertEqual([(event['room'], event['seconds']) for event in events], [('bedroom', 20)])
        self.assertEqual(run.llm['trigger'], 'standing_still')
        packet = ToolSession(run).prepare()
        self.assertEqual((packet['state'], packet['room'], packet['posture_seconds']), ('standing', '卧室', 26))


class ApartmentModelRouteTests(unittest.IsolatedAsyncioTestCase):
    async def test_resident_model_can_choose_lit_detour_and_change_destination(self):
        service = Service(Repository(':memory:'))
        self.addCleanup(service.close)

        def at_bedside(*, living_lit=True):
            run = service.create({'layout_id': LAYOUT, 'mode': 'llm', 'resident_mode': 'llm',
                                  'autonomous': True, 'resident_seed': 4})
            if living_lit:
                run.world.turn_on_light('living')
            run.world.rise()
            for _ in range(80):
                run.advance(.05)
            return run

        class Choice:
            configured = True
            model = 'apartment-test-model'

            def __init__(self, action, route='direct'):
                self.arguments = {'action': action, 'route': route}

            async def complete(self, messages, tools, **_):
                return {'tool_calls': [{'function': {'name': TOOL_NAME,
                        'arguments': dumps(self.arguments)}}]}, {'total_tokens': 1}

        shortest, flexible = at_bedside(), at_bedside()
        await drive_resident(shortest, Choice('walk_to_water'))
        await drive_resident(flexible, Choice('walk_to_water', 'prefer_lit'))
        self.assertEqual(shortest.world.actor, flexible.world.actor)
        self.assertNotEqual(shortest.world.targets, flexible.world.targets)

        dark_direct = at_bedside(living_lit=False)
        dark_detour = at_bedside(living_lit=False)
        await drive_resident(dark_direct, Choice('walk_to_water'))
        await drive_resident(dark_detour, Choice('walk_to_water', 'via_living'))
        self.assertNotEqual(dark_direct.world.targets, dark_detour.world.targets)
        plan = dark_detour.repo.traces(dark_detour.id)[-1]
        self.assertEqual(plan['type'], '老人决策')
        self.assertIn('客餐厅', plan['output']['planned_rooms'])
        self.assertEqual(ToolSession(dark_detour).prepare()['state'], 'standing')
        dark_detour.advance(.05)
        self.assertEqual(ToolSession(dark_detour).prepare()['state'], 'walking')
        for _ in range(78):
            flexible.advance(.05)
        self.assertEqual(flexible.world.actor['state'], 'walking')

        flexible.resident_request_after = 0
        flexible.world.resident.next_decision = flexible.world.time
        await drive_resident(flexible, Choice('walk_to_bathroom'))
        self.assertEqual(flexible.world.targets[-1], APARTMENT['objects']['toilet']['access'])
        care_packet = ToolSession(flexible).prepare()
        self.assertEqual(care_packet['state'], 'walking')
        self.assertNotIn('body', care_packet)
        self.assertNotIn('targets', care_packet)
        self.assertNotIn('goal', care_packet)

        flexible.world.receive_reminder()
        flexible.resident_request_after = 0
        await drive_resident(flexible, Choice('follow_reminder'))
        flexible.advance(.05)
        self.assertEqual(flexible.session['feedback_source'], 'simulated_reminder')
        flexible.resident_request_after = 0
        flexible.world.resident.next_decision = flexible.world.time
        await drive_resident(flexible, Choice('walk_to_entry'))
        self.assertIsNone(flexible.session['feedback_source'])
        self.assertEqual(flexible.llm['trigger'], 'return_interrupted')
