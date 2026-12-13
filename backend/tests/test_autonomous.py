import asyncio
import json
import unittest

from app.llm_agent import drive
from app.service import Service
from app.simulation import World
from app.storage import Repository


def advance(world, seconds):
    for _ in range(round(seconds * 20)):
        world.advance(.05)


class AutonomousTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.service = Service(Repository(':memory:'))
        self.addCleanup(self.service.close)

    def test_one_start_keeps_monitoring_after_first_return_and_explicit_end_stops(self):
        run = self.service.create({'autonomous': True, 'prior_wakes': 0, 'resident_seed': 1})
        self.service.command(run.id, 'start', 'start_demo')
        for _ in range(160):
            self.service.step(.25)
            if run.session and run.session['status'] == 'completed':
                break
        first = run.session['id']
        self.assertEqual(run.session['status'], 'completed')
        self.assertTrue(run.world.light)
        self.assertTrue(any(e['output'] and e['output'].get('behavior') == 'drinking'
                            for e in self.service.repo.traces(run.id)))
        self.assertTrue(run.world.started and not run.world.paused)
        for _ in range(1300):
            self.service.step(.25)
            if run.session['id'] != first and run.session['status'] == 'completed':
                break
        second = run.session['id']
        self.assertNotEqual(second, first)
        self.assertEqual(run.session['status'], 'completed')
        self.assertEqual(self.service.repo.history_detail(first)['status'], 'completed')
        for _ in range(600):
            self.service.step(.25)
            if run.session['id'] != second:
                break
        self.assertNotEqual(run.session['id'], second)
        self.service.command(run.id, 'end', 'end_demo')
        stopped_at = run.world.time
        self.service.step(2)
        self.assertEqual(run.world.time, stopped_at)
        self.assertEqual(self.service.repo.history_detail(run.session['id'])['status'], 'interrupted')
        with self.assertRaises(ValueError):
            run.command('resume')

    def test_same_resident_continues_toward_water_after_lighting_changes(self):
        dark = World(autonomous=True, started=True, resident_seed=1)
        while dark.actor['state'] != 'standing' and dark.time < 25:
            dark.advance(.05)
        self.assertEqual(dark.actor['state'], 'standing')
        lit = World(**dark.state())
        lit.light = True
        advance(dark, 1)
        advance(lit, 1)
        self.assertEqual(dark.actor['state'], 'standing')
        self.assertEqual(lit.actor['state'], 'walking')
        self.assertEqual(lit.resident.goal, 'water')

    async def test_late_model_reminder_is_discarded_after_observed_return(self):
        run = self.service.create({'autonomous': True, 'mode': 'llm', 'light': True, 'resident_seed': 1})
        run.command('start_demo')
        for _ in range(500):
            run.advance(.05)
            if run.session:
                break
        self.assertTrue(run.llm['pending'])
        entered = asyncio.Event()
        release = asyncio.Event()

        class SlowModel:
            model = 'test-model'

            async def complete(self, messages, tools):
                packet = json.loads(messages[-1]['content'])
                assert not {'thirst', 'goal', 'initial_thirst'} & packet.keys()
                entered.set()
                await release.wait()
                return {'tool_calls': [{'id': 'late', 'function': {'name': 'send_reminder', 'arguments': {
                    'reason': '离床', 'evidence_ids': [packet['evidence_id']]}}}]}, {'total_tokens': 20}

        task = asyncio.create_task(drive(run, SlowModel()))
        await asyncio.wait_for(entered.wait(), 1)
        before = run.world.time
        advance(run, 27)
        self.assertGreater(run.world.time, before)
        self.assertEqual(run.session['status'], 'completed')
        release.set()
        await asyncio.wait_for(task, 1)
        self.assertEqual(run.assessment['total'], 0)
        self.assertEqual(run.session['succeeded'], [])
        self.assertIsNone(run.world.resident.reminder_at)

    def test_autonomous_light_failure_keeps_simulation_running(self):
        run = self.service.create({'autonomous': True, 'fail_light': True, 'resident_seed': 1})
        run.command('start_demo')
        advance(run, 30)
        self.assertFalse(run.world.paused)
        self.assertFalse(run.world.light)
        entries = self.service.repo.traces(run.id)
        first = next(e for e in entries if e['type'] == '离床事件')['session_id']
        self.assertEqual(sum(e['session_id'] == first and e['type'] == '工具失败' for e in entries), 1)

    def test_seeded_behavior_differs_and_a_long_seated_stay_triggers_recheck(self):
        def observe(seed):
            run = self.service.create({'autonomous': True, 'resident_seed': seed, 'prior_wakes': 0})
            run.command('start_demo')
            for _ in range(4500):
                run.advance(.05)
                if run.session and run.session['status'] == 'completed':
                    break
            self.assertEqual(run.session['status'], 'completed')
            entries = self.service.repo.traces(run.id)
            behaviors = [(e['output']['behavior'], e['time']) for e in entries if e.get('output') and 'behavior' in e['output']]
            return behaviors, entries

        short, _ = observe(1)
        long, entries = observe(9)
        self.assertEqual(observe(9)[0], long)
        self.assertNotIn('seated', [behavior for behavior, _ in short])
        self.assertIn('seated', [behavior for behavior, _ in long])
        self.assertTrue(any(e['type'] == '观察计时' for e in entries))
        self.assertGreater(long[-1][1] - long[0][1], 120)
