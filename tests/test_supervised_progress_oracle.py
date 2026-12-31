"""Independent per-tick scalar model; never calls production controls."""
from itertools import product
import unittest

from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from noyau.supervised_progress import prepare_progress, adopt_progress
from progress_support import fixture, policy, request, facts


def reference(expiry, response, hold, frontier_budget):
    # Literal two-stage test contract: products at active ticks 1 and 4,
    # cost 2 per product, 6 initially reserved, no automatic resume.
    mode, pieces, frontiers = "running", 0, 0
    for tick in range(1, 9):
        milestone = mode == "running" and tick in (1, 4)
        condition = mode == "running" and tick == expiry
        if not (milestone or condition or tick == 8):
            continue
        frontiers += 1
        if milestone:
            pieces += 1
            if pieces == 2:
                mode = "completed"
        changed = mode == "running" and tick >= expiry and response != "continue"
        if changed:
            mode = "paused" if response == "pause" else "cancelled"
        reason = ("supervision" if changed else "target" if tick == 8
                  else "frontier_budget" if frontiers == frontier_budget else None)
        if reason is not None:
            remaining = 6 - 2 * pieces if mode in ("running", "paused") else 0
            held = mode == "running" or mode == "paused" and hold
            return (tick, mode, 20 - 2 * pieces, pieces, remaining, held), reason, pieces
    raise AssertionError("Finite reference did not stop")


class ProgressScalarOracle(unittest.TestCase):
    def test_reference_has_handwritten_expectations(self):
        self.assertEqual(reference(2, "pause", True, 8),
                         ((2, "paused", 18, 1, 4, True), "supervision", 1))
        self.assertEqual(reference(1, "cancel", False, 8),
                         ((1, "cancelled", 18, 1, 0, False), "supervision", 1))
        self.assertEqual(reference(4, "cancel", True, 8),
                         ((8, "completed", 16, 2, 0, False), "target", 2))
        self.assertEqual(reference(2, "pause", False, 1),
                         ((1, "running", 18, 1, 4, True), "frontier_budget", 1))

    def test_profiles_pauses_restarts_responses_expiries_and_frontier_limits(self):
        cases = 0
        for kind, hold, restart, expiry, response, budget in product(
                ("fixed", "work"), (False, True), (False, True), (1, 2, 4, 7),
                ("continue", "pause", "cancel"), (1, 8)):
            with self.subTest(kind=kind, hold=hold, restart=restart, expiry=expiry,
                              response=response, budget=budget):
                o, handles = fixture(kind=kind, pause_policy="hold" if hold else "release", end=expiry)
                if restart:
                    loaded = restore_conditioned(export_conditioned(o))
                    o, handles = loaded.owner, loaded.handles
                h = handles["A"]; p = policy(h, on_unknown=response)
                q = request(o, max_frontiers=budget); before = export_conditioned(o)
                plan = prepare_progress(o, p, q)
                self.assertTrue(plan.accepted, plan.reason)
                result = adopt_progress(o, plan, policy=p, request=q)
                expected, reason, events = reference(expiry, response, hold, budget)
                self.assertEqual(facts(result, h), expected)
                self.assertEqual((plan.reason, plan.event_count), (reason, events))
                self.assertEqual(plan.complete, reason == "target")
                self.assertEqual(plan.reached_at, result.now)
                self.assertEqual(export_conditioned(o), before)
                # Restart preserves the actual reached frontier, not the target.
                reloaded = restore_conditioned(export_conditioned(result))
                self.assertEqual(facts(reloaded.owner, reloaded.handles["A"]), expected)
                cases += 1
        self.assertEqual(cases, 192)
        print(f"C05S_PROGRESS_ORACLE_CASES={cases}")


if __name__ == "__main__":
    unittest.main()
