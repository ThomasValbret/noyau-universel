"""Opt-in M4 comparison with the local, pinned Git objects of PR 43."""

from math import nextafter
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "764dade8c404430af7ff4dc1efd3a7284f4fdb1f"


def prepare(directory):
    for module in ("__init__", "numeric", "f03_matiere/__init__", "f03_matiere/degradation"):
        path = f"inventaire/{module}.py"
        data = subprocess.check_output(
            ["git", "--no-replace-objects", "cat-file", "blob", f"{REFERENCE}:{path}"], cwd=ROOT
        )
        output = directory / path
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)


def compare():
    from inventaire.f03_matiere.degradation import WearLaw
    from test_m4_wear import CLOCK, assessment, check_dispatch

    class ReferenceTests(unittest.TestCase):
        def test_literal_estimates_and_proposed_judgments(self):
            # Hand-computed fractions. Only 1/3 requires an approximate comparison.
            for initial, elapsed, life, expected in (
                (1, 0, 8, 1), (1, 2, 8, 0.75), (1, 4, 8, 0.5), (1, 5, 8, 0.375),
                (0.25, 4, 8, 0), (1, 10, 8, 0), (1, 2, 3, 1/3),
                (nextafter(0.5, 0), 0, 8, nextafter(0.5, 0)), (1, 2**53, 2**53, 0),
            ):
                with self.subTest(initial=initial, elapsed=elapsed, life=life):
                    value = WearLaw(use_lifetime=life).condition(
                        initial, elapsed, use_fraction=1, preserved=True)
                    if life == 3:
                        self.assertAlmostEqual(value, expected, delta=1e-15)
                    else:
                        self.assertEqual(value, expected)
                    ev = assessment(WearLaw, initial=initial, lifetime=CLOCK.duration(life),
                                    observed=CLOCK.instant(elapsed), available=CLOCK.instant(elapsed),
                                    until=CLOCK.instant(elapsed + 1))
                    self.assertIs(ev.value, expected >= 0.5)

        def test_real_dispatch(self):
            check_dispatch(self, WearLaw, lifetime=8, expected="satisfied")
            check_dispatch(self, WearLaw, lifetime=4, expected="refused")
            check_dispatch(self, WearLaw, lifetime=8, expected="expired", now=6)

        def test_invalid_inputs_at_source(self):
            with self.assertRaises(ValueError):
                WearLaw(use_lifetime=0)
            for value in (float("nan"), -1, 1.01):
                with self.assertRaises(ValueError):
                    WearLaw(use_lifetime=8).condition(value, 1, use_fraction=1, preserved=True)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReferenceTests)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        prepare(Path(temporary))
        sys.path[:0] = [temporary, str(ROOT), str(ROOT / "tests")]
        sys.exit(0 if compare() else 1)
