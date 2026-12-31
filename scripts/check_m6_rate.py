"""Opt-in M6 comparison against pinned local Git objects from PR 43."""

from dataclasses import replace
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "7787759c2c5a8730c58a19be151f544185358100"


def prepare(directory):
    for module in ("__init__", "numeric", "f03_matiere/__init__", "f03_matiere/capability_fields"):
        path = f"inventaire/{module}.py"
        data = subprocess.check_output(
            ["git", "--no-replace-objects", "cat-file", "blob", f"{REFERENCE}:{path}"], cwd=ROOT
        )
        output = directory / path
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)


def compare():
    from inventaire.f03_matiere import capability_fields as provider
    from examples.m6_rate import propose
    from test_m6_rate import BASE, ZERO, check_nominal, check_zero, facts
    from test_resource_activities import clock
    from test_work_resources import make, start

    schema = {"rate": provider.Field("number", unit="work/tick", minimum=0, maximum=2**53)}

    class ReferenceTests(unittest.TestCase):
        def test_literal_resolution_and_effective_rate(self):
            for nominal, local, expected in ((2, None, 2), (2, 0, 0), (0, 3, 3),
                                             (3, 1, 1), (2, 2**53, 2**53)):
                with self.subTest(nominal=nominal, local=local):
                    base = {"rate": nominal}
                    override = None if local is None else {"rate": local}
                    self.assertEqual(provider.resolve(schema, base, override), {"rate": expected})
                    self.assertEqual(base, {"rate": nominal})
                    if override is not None:
                        self.assertEqual(override, {"rate": local})
                    owner = start(make())
                    plan = propose(owner, replace(BASE, amount=nominal), at=clock().instant(1),
                                   override=None if local is None else replace(BASE, amount=local),
                                   provider=provider)
                    self.assertEqual(facts(owner.commit(plan)), (1, 2, expected, 20, 0, 10))

        def test_real_milestones_reservations_and_restart_of_work(self):
            check_nominal(self, check_zero(self, provider), provider)

        def test_source_domain_and_integer_boundary(self):
            for data in ({"other": 1}, {"rate": -1}, {"rate": True}, {"rate": float("inf")}):
                with self.subTest(data=data), self.assertRaises((ValueError, TypeError)):
                    provider.resolve(schema, data)
            # The float profile loses the low bit. M6 must reject before conversion.
            large = 2**53 + 1
            self.assertEqual(float(large), 2**53)
            with self.assertRaises(ValueError):
                propose(start(make()), BASE, override=replace(BASE, amount=large),
                        at=clock().instant(1), provider=provider)

        def test_late_effect_refusal_keeps_old_rate_and_resources(self):
            owner = start(make(refuse="stage-1"))
            plan = propose(owner, BASE, override=ZERO, at=clock().instant(6), provider=provider)
            self.assertFalse(plan.accepted)
            self.assertEqual(plan.failed_event.stage, "stage-1")
            self.assertEqual((plan.events, plan.effects, plan.result), ((), (), None))
            self.assertEqual(facts(owner), (0, 0, 2, 20, 0, 10))

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReferenceTests)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        prepare(Path(temporary))
        sys.path[:0] = [temporary, str(ROOT), str(ROOT / "tests")]
        sys.exit(0 if compare() else 1)
