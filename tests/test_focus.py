"""Deterministic timer, rewards and restart tests, using a controllable clock."""
import copy
import unittest
import _ctx
from smartpet.focus import FocusModel


class FocusTests(unittest.TestCase):
    def setUp(self):
        self.clock = 1000.0
        self.cfg = {}
        self.model = FocusModel(self.cfg, clock=lambda: self.clock)

    def advance(self, seconds):
        event = None
        for _ in range(seconds):
            self.clock += 1
            event = self.model.tick() or event
        return event

    def test_complete_once_and_feed(self):
        self.model.start(25)
        event = self.advance(1500)
        self.assertEqual(event["kind"], "completed")
        self.assertEqual((self.model.data["xp"], self.model.data["snacks"]), (50, 4))
        self.assertIsNone(self.advance(60))
        self.assertEqual(self.model.data["sessions"], 1)
        self.assertEqual(self.model.data["total_seconds"], 1500)
        self.assertEqual(len(self.model.data["history"]), 1)
        for _ in range(4):
            self.assertTrue(self.model.feed())
        self.assertFalse(self.model.feed())
        self.assertEqual(self.model.level, 2)
        self.assertEqual(self.model.data["xp"], 110)
        self.assertEqual(self.model.data["affection"], 13)

    def test_pause_resume_excludes_paused_time(self):
        self.model.start(1)
        self.advance(20)
        self.model.pause()
        self.advance(3600)
        self.assertEqual(self.model.remaining, 40)
        self.model.resume()
        self.assertEqual(self.advance(40)["kind"], "completed")

    def test_restart_requires_resume_and_never_counts_offline_time(self):
        self.model.start(1)
        self.advance(20)
        cfg = copy.deepcopy(self.cfg)
        self.clock += 86400
        restored = FocusModel(cfg, clock=lambda: self.clock, service=self.model.service)
        self.assertFalse(restored.running)
        self.assertEqual(restored.remaining, 40)
        self.assertEqual(restored.data["sessions"], 0)
        self.assertIsNone(restored.tick())
        self.assertTrue(restored.resume())
        for _ in range(40):
            self.clock += 1
            restored.tick()
        self.assertEqual(restored.data["sessions"], 1)
        again = FocusModel(copy.deepcopy(cfg), clock=lambda: self.clock, service=self.model.service)
        self.assertIsNone(again.tick())
        self.assertEqual(again.data["sessions"], 1)

    def test_sleep_gap_and_clock_regression_pause_without_credit(self):
        self.model.start(1)
        self.advance(20)
        self.clock += 7200
        self.assertEqual(self.model.tick()["kind"], "interrupted")
        self.assertEqual(self.model.remaining, 40)
        self.model.resume()
        self.clock -= 10
        self.assertEqual(self.model.tick()["kind"], "interrupted")
        self.assertEqual(self.model.remaining, 40)

    def test_cancel_and_rest_have_no_rewards(self):
        self.model.start(1)
        self.assertFalse(self.model.start(5))
        self.advance(59)
        self.model.cancel()
        self.assertEqual(self.model.data["sessions"], 0)
        self.assertEqual(self.model.data["snacks"], 3)
        self.model.start(5, rest=True)
        self.assertEqual(self.advance(300)["kind"], "rested")
        self.assertEqual(self.model.data["xp"], 0)

    def test_pause_on_completion_keeps_reward(self):
        self.model.start(1)
        self.advance(59)
        self.clock += 1
        self.assertEqual(self.model.pause()["kind"], "completed")
        self.assertEqual(self.model.data["sessions"], 1)
        self.assertFalse(self.model.resume())

    def test_malformed_data_is_sanitized(self):
        model = FocusModel({"focus_growth": {"xp": "bad", "snacks": -5,
                           "elapsed": float("nan"), "history": None, "phase": "oops"}})
        self.assertEqual(model.data["xp"], 0)
        self.assertEqual(model.data["snacks"], 0)
        self.assertEqual(model.data["elapsed"], 0)
        self.assertEqual(model.data["history"], [])
        self.assertEqual(model.data["phase"], "idle")


if __name__ == "__main__":
    unittest.main()
