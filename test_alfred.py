"""Tests for the LangGraph Alfred twin. No overrides, no forced passes:
every test asserts on the graph's actual returned state and can fail.
Practice/simulated data only (Will's SQL practice DB)."""
import unittest

from alfred import (DEMO_TASK, MAX_STEPS, MODE, mao_check, parcel_lookup,
                    run_task)


class TestTools(unittest.TestCase):
    def test_parcel_lookup_returns_exact_erie_row(self):
        row = parcel_lookup("1810 W Erie Ave")
        self.assertTrue(row["found"])
        self.assertEqual(row["address"], "1810 W Erie Ave")
        self.assertEqual(row["city"], "Philadelphia")
        self.assertEqual(row["status"], "WARM")
        self.assertEqual(row["arv"], 185000)
        self.assertEqual(row["asking"], 142000)

    def test_parcel_lookup_unknown_address_not_found(self):
        row = parcel_lookup("999 Nowhere Rd")
        self.assertFalse(row["found"])

    def test_mao_check_math_exact(self):
        # 0.70 x 185,000 - 30,000 - 10,000 = 89,500
        self.assertEqual(mao_check(185000, 30000)["mao"], 89500)
        self.assertEqual(mao_check(100000, 0)["mao"], 60000)
        self.assertEqual(mao_check(210000, 15000)["mao"], 122000)


class TestLoop(unittest.TestCase):
    def test_mode_is_real_langgraph(self):
        # Same convention as the port: a silent adapter fallback must
        # fail loudly. The repo venv has langgraph installed.
        self.assertEqual(MODE, "langgraph")

    def test_demo_task_runs_end_to_end_and_terminates(self):
        s = run_task(DEMO_TASK)
        self.assertEqual(s["status"], "answered")
        self.assertEqual(s["steps"], 2)  # lookup cycle + MAO cycle
        self.assertEqual(s["parcel"]["status"], "WARM")
        self.assertEqual(s["mao"], 89500)
        self.assertIn("$89,500", s["final_answer"])
        self.assertIn("$142,000", s["final_answer"])
        self.assertIn("would not PASS", s["final_answer"])

    def test_trace_has_thought_action_observation_in_order(self):
        s = run_task(DEMO_TASK)
        kinds = [e["kind"] for e in s["trace"]]
        self.assertEqual(
            kinds,
            ["Thought", "Action", "Observation",
             "Thought", "Action", "Observation",
             "Thought", "Final"])
        actions = [e["text"] for e in s["trace"] if e["kind"] == "Action"]
        self.assertIn("parcel_lookup", actions[0])
        self.assertIn("mao_check", actions[1])

    def test_unknown_address_stops_gracefully_no_invented_numbers(self):
        s = run_task("What do we know about 999 Nowhere Rd, and what's "
                     "the max allowable offer if repairs were $30,000?")
        self.assertEqual(s["status"], "answered")
        self.assertFalse(s["parcel"]["found"])
        self.assertFalse(s.get("mao_checked", False))
        observations = [e["text"] for e in s["trace"]
                        if e["kind"] == "Observation"]
        self.assertIn("No parcel found", observations[0])
        self.assertIn("Not found", s["final_answer"])
        # The only dollar figures allowed anywhere are the task's own
        # repairs figure and the rule's constants — no invented ARV/MAO.
        self.assertNotIn("$89,500", s["final_answer"])

    def test_step_cap_prevents_infinite_looping(self):
        # With a cap of 1, the run must still terminate with an answer
        # after exactly one tool cycle instead of looping for the MAO.
        s = run_task(DEMO_TASK, max_steps=1)
        self.assertEqual(s["steps"], 1)
        self.assertLessEqual(s["steps"], 1)
        self.assertTrue(s["final_answer"])
        self.assertEqual(s["trace"][-1]["kind"], "Final")

    def test_default_cap_is_six(self):
        self.assertEqual(MAX_STEPS, 6)


class TestGateVerdict(unittest.TestCase):
    """Flagship gate contract: named block reasons, screening only,
    no self-approval. Asserts on the gate dict in the returned state."""

    def test_demo_parcel_blocked_with_named_reason(self):
        s = run_task(DEMO_TASK)
        self.assertEqual(s["gate"]["verdict"], "BLOCKED")
        self.assertEqual(s["gate"]["reasons"], ["asking_above_mao"])
        self.assertTrue(s["gate"]["requires_human_approval"])

    def test_unknown_parcel_blocked_not_found(self):
        s = run_task("What do we know about 999 Nowhere Rd, and what's "
                     "the max allowable offer if repairs were $30,000?")
        self.assertEqual(s["gate"]["verdict"], "BLOCKED")
        self.assertEqual(s["gate"]["reasons"], ["parcel_not_found"])

    def test_no_repairs_screened_not_passed(self):
        s = run_task("What do we know about 1810 W Erie Ave?")
        self.assertEqual(s["gate"]["verdict"], "SCREENED")
        self.assertEqual(s["gate"]["reasons"],
                         ["mao_not_computed_no_repairs_figure"])
        self.assertFalse(s.get("mao_checked", False))

    def test_gate_line_in_final_answer(self):
        s = run_task(DEMO_TASK)
        self.assertIn("Gate verdict: BLOCKED", s["final_answer"])
        self.assertIn("approves nothing itself", s["final_answer"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
