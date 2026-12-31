"""Literal independent material/mode expectations, not production replay."""
import unittest

from noyau.activity_supervision import WorkGuard, SupervisionPolicy
from noyau.condition_dispatch_state import export_conditioned, restore_conditioned
from condition_support import adopt, advance, evidence, origin
from test_activity_supervision import fixture, perform, materials


class SupervisionScalarOracle(unittest.TestCase):
    def test_fixed_work_hold_release_judgments_and_restarts(self):
        cases = 0
        for kind in ("fixed", "work"):
            for pause in ("hold", "release"):
                for restored in (False, True):
                    for judgment in ("true", "false", "missing", "unknown", "expired", "invalidated", "future"):
                        for operation in ("continue", "pause", "cancel"):
                            with self.subTest(kind=kind, pause=pause, restored=restored,
                                              judgment=judgment, operation=operation):
                                o, hs = fixture(kind=kind, pause_policy=pause)
                                if judgment != "missing":
                                    value = False if judgment == "false" else None if judgment == "unknown" else True
                                    kwargs = {"end": 1} if judgment == "expired" else {"start": 2} if judgment == "future" else {}
                                    o = adopt(o, "record", evidence(o.conditions, value=value, **kwargs))
                                    if judgment == "invalidated":
                                        o = adopt(o, "invalidate", o.conditions.entries["g"].ticket, "retracted", origin())
                                if restored:
                                    loaded = restore_conditioned(export_conditioned(o)); o, hs = loaded.owner, loaded.handles
                                before = export_conditioned(o)
                                p = SupervisionPolicy([WorkGuard(hs["A"], ["g"], operation, operation)])
                                result = perform(o, p)
                                effective = "continue" if judgment == "true" else operation
                                expected_mode = {"continue": "running", "pause": "paused", "cancel": "cancelled"}[effective]
                                expected_reserved = 0 if effective == "cancel" else 4
                                expected_held = effective != "cancel" and not (effective == "pause" and pause == "release")
                                self.assertEqual(result.group.read(hs["A"]).mode, expected_mode)
                                self.assertEqual(materials(result), (18, 1, expected_reserved, expected_held))
                                self.assertEqual(result.now.ticks, 1)
                                state = result.group.read(hs["A"])
                                self.assertEqual(state.elapsed if kind == "fixed" else state.acquired,
                                                 1 if kind == "fixed" else 2)
                                self.assertEqual(export_conditioned(o), before)
                                # Loading the adopted state does not repeat control or production.
                                loaded = restore_conditioned(export_conditioned(result))
                                future = advance(loaded.owner, 5)
                                if effective == "continue":
                                    self.assertEqual(materials(future), (16, 2, 0, False))
                                    self.assertEqual(future.group.read(loaded.handles["A"]).mode, "completed")
                                else:
                                    self.assertEqual(materials(future), (18, 1, expected_reserved, expected_held))
                                    self.assertEqual(future.group.read(loaded.handles["A"]).mode, expected_mode)
                                cases += 1
        self.assertEqual(cases, 168)
        print(f"C05R_SUPERVISION_ORACLE_CASES={cases}")


if __name__ == "__main__":
    unittest.main()
