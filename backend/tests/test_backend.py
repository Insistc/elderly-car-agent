import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import create_app
from app.risk import evaluate
from app.storage import Repository


class BackendTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "test.sqlite3"
        self.app = create_app(self.path, auto_tick=False)
        self.client = TestClient(self.app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.temp.cleanup()

    def create(self, **options):
        r = self.client.post("/api/v1/runs", json=options)
        self.assertEqual(r.status_code, 200)
        return r.json()["run_id"]

    def command(self, run, name, **extra):
        return self.client.post(f"/api/v1/runs/{run}/commands", json={"request_id": str(uuid4()), "name": name, **extra})

    def advance(self, seconds):
        for _ in range(round(seconds * 20)):
            self.app.state.service.step(.05)

    def snapshot(self, run):
        return self.client.get(f"/api/v1/runs/{run}/snapshot").json()

    def trace(self, run):
        return self.client.get(f"/api/v1/runs/{run}/trace").json()["entries"]

    def test_normal_observes_and_spontaneously_returns(self):
        run = self.create(prior_wakes=0, light=True, self_return=True)
        self.command(run, "rise")
        self.advance(5)
        self.assertEqual(self.snapshot(run)["risk"], 30)
        self.assertTrue(any(e.get("output", {}) and e["output"].get("decision") == "observe" for e in self.trace(run)))
        self.advance(30)
        state = self.snapshot(run)
        self.assertEqual(state["session_status"], "completed")
        self.assertEqual(state["feedback_source"], "spontaneous")
        self.assertFalse(any(e["type"] == "工具成功" for e in self.trace(run)))

    def test_same_resident_changed_conditions_trigger_reminder(self):
        for options in ({"prior_wakes": 0, "light": False}, {"prior_wakes": 2, "light": True}):
            run = self.create(**options, self_return=True)
            self.command(run, "rise")
            self.advance(20)
            self.assertEqual(self.snapshot(run)["feedback_source"], "simulated_reminder")
            self.assertTrue(any(e["type"] == "工具成功" for e in self.trace(run)))

    def test_complete_feedback_and_persisted_evidence(self):
        run = self.create()
        self.command(run, "rise")
        self.advance(3)
        self.assertEqual(self.snapshot(run)["count"], 2)
        self.advance(2)
        state = self.snapshot(run)
        self.assertEqual((state["risk"], state["peak"], state["count"], state["light"]), (55, 65, 3, True))
        self.assertFalse(state["options"]["light"], "开灯后仍须保留初始设置，刷新不能改变重置参数")
        self.assertEqual(sum(f["score"] for f in state["assessment"]["factors"]), 55)
        self.advance(10)
        self.assertEqual(self.snapshot(run)["session_status"], "completed")
        self.assertEqual(self.snapshot(run)["risk"], 0)
        self.assertEqual(self.snapshot(run)["feedback_source"], "simulated_reminder")
        traces = self.trace(run)
        self.assertEqual(sum(e["type"] == "回床事件" for e in traces), 1)
        self.assertTrue(any(e["type"] == "记忆查询" and e["output"]["history"]["mean"] == 1 for e in traces))
        with self.app.state.service.repo.db as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM sessions WHERE status='completed'").fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT COUNT(*) FROM actions").fetchone()[0], 2)

    def test_ignore_feedback_checks_escalation_once(self):
        run = self.create(response="ignore")
        self.command(run, "rise")
        self.advance(125)
        self.assertEqual(self.snapshot(run)["risk"], 65)
        self.assertEqual(self.snapshot(run)["session_status"], "waiting_feedback")
        self.advance(200)
        self.assertEqual(self.snapshot(run)["risk"], 75)
        actions = [e for e in self.trace(run) if e["type"] == "工具成功"]
        self.assertEqual(sum(e["output"]["action"]["tool"] == "notify_family" for e in actions), 1)

    def test_pause_idempotency_and_invalid_input(self):
        run = self.create(light=True, response="ignore")
        body = {"request_id": "repeat", "name": "rise"}
        for _ in range(2):
            self.assertEqual(self.client.post(f"/api/v1/runs/{run}/commands", json=body).status_code, 200)
        self.command(run, "pause")
        self.advance(20)
        self.assertEqual(self.snapshot(run)["time"], 0)
        self.command(run, "resume")
        self.advance(5)
        self.assertEqual(self.snapshot(run)["count"], 3)
        self.assertEqual(self.snapshot(run)["peak"], 55)
        self.assertEqual(self.command(run, "rise").status_code, 409)
        self.assertEqual(self.command(run, "nonsense").status_code, 422)
        body["name"] = "walk"
        self.assertEqual(self.client.post(f"/api/v1/runs/{run}/commands", json=body).status_code, 409)

    def test_failed_light_never_claims_success(self):
        run = self.create(fail_light=True)
        self.command(run, "rise")
        self.advance(5)
        state = self.snapshot(run)
        self.assertFalse(state["light"])
        self.assertEqual(state["risk"], 65)
        self.assertEqual(state["session_status"], "needs_attention")
        self.assertTrue(state["paused"])
        self.assertEqual(self.command(run, "resume").status_code, 409)
        self.assertFalse(any(e["type"] == "任务完成" for e in self.trace(run)))

    def test_reset_keeps_old_run_and_cancels_response(self):
        old = self.create()
        self.command(old, "rise")
        self.advance(5)
        payload = {"request_id": "reset-once", "response": "ignore"}
        new = self.client.post(f"/api/v1/runs/{old}/reset", json=payload).json()["run_id"]
        self.assertEqual(self.client.post(f"/api/v1/runs/{old}/reset", json=payload).json()["run_id"], new)
        self.advance(10)
        self.assertEqual(self.snapshot(new)["count"], 2)
        self.assertEqual(self.snapshot(new)["session_status"], "idle")
        self.assertTrue(self.snapshot(old)["retired"])
        self.assertEqual(self.command(old, "rise").status_code, 409)
        self.assertFalse(any(e["type"] == "回床事件" for e in self.trace(old)))

    def test_restart_recovers_without_repeating_tools(self):
        run = self.create(response="ignore")
        self.command(run, "rise")
        self.advance(6)
        original = self.snapshot(run)
        self.client.__exit__(None, None, None)
        self.app = create_app(self.path, auto_tick=False)
        self.client = TestClient(self.app)
        self.client.__enter__()
        restored = self.snapshot(run)
        self.assertTrue(restored["paused"])
        self.assertEqual(restored["session_id"], original["session_id"])
        self.assertEqual(restored["risk"], 55)
        self.command(run, "resume")
        self.command(run, "walk")
        self.advance(2)
        self.command(run, "return")
        self.assertEqual(self.snapshot(run)["session_status"], "waiting_feedback")
        self.advance(20)
        self.assertEqual(self.snapshot(run)["session_status"], "completed")
        self.assertEqual(self.snapshot(run)["feedback_source"], "manual")
        self.assertEqual(sum(e["type"] == "工具成功" for e in self.trace(run)), 2)

    def test_multiple_sessions_separate_peak_and_actions(self):
        run = self.create()
        self.command(run, "rise")
        self.advance(15)
        first = self.snapshot(run)["session_id"]
        self.command(run, "rise")
        self.advance(15)
        second = self.snapshot(run)
        self.assertNotEqual(first, second["session_id"])
        self.assertEqual(second["count"], 4)
        self.assertEqual(second["peak"], 55)


class RuleTests(unittest.TestCase):
    def test_duration_and_history_boundaries(self):
        for duration, expected in [(59, 0), (60, 5), (119, 5), (120, 10), (299, 10), (300, 20)]:
            result = evaluate(in_bed=False, duration=duration, wake_count=3, history={"nights": 7, "mean": 1}, light=True, hour=23)
            self.assertEqual(next(f["score"] for f in result["factors"] if f["code"] == "duration"), expected)
        result = evaluate(in_bed=False, duration=0, wake_count=3, history={"nights": 0, "mean": None}, light=True, hour=23)
        self.assertEqual(result["total"], 45)

    def test_midnight_keeps_night_count(self):
        repo = Repository(":memory:")
        repo.seed("test")
        repo.behavior("test", "e1", "bed_exit", 800, {})
        self.assertEqual(repo.memory("test", 900)["wake_count"], 3)
        self.assertEqual(repo.memory("test", 900)["night_id"], "2026-09-15")
        repo.close()
