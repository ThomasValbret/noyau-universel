"""Opt-in M7 comparison against pinned local Git objects from PR 43."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "7787759c2c5a8730c58a19be151f544185358100"


def prepare(directory):
    for module in ("__init__", "numeric", "f05_reseaux/__init__", "f05_reseaux/thermal_exchange"):
        path = f"inventaire/{module}.py"
        data = subprocess.check_output(
            ["git", "--no-replace-objects", "cat-file", "blob", f"{REFERENCE}:{path}"], cwd=ROOT
        )
        output = directory / path
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)


def compare():
    from inventaire.f05_reseaux.thermal_exchange import split_power
    from test_m7_heat import CLOCK, check_claim, check_full_circuit, ledger, quantities, request

    class ReferenceTests(unittest.TestCase):
        def test_literal_watts_and_joules(self):
            # End ticks on a half-second clock, starting at tick 4.
            for power, share, end, pair, expected in (
                (8, 0.25, 7, (2, 6), (8, 3, 9)),
                (8, 0.75, 7, (6, 2), (8, 9, 3)),
                (8, 0.0, 7, (0, 8), (8, 0, 12)),
                (8, 1.0, 7, (8, 0), (8, 12, 0)),
                (3, 0.5, 8, (1.5, 1.5), (14, 3, 3)),
                (0, 0.25, 7, (0, 0), (20, 0, 0)),
            ):
                with self.subTest(power=power, share=share, end=end):
                    self.assertEqual(split_power(power, share), pair)
                    before = ledger()
                    plan = request(before, split_power, power=power, local_fraction=share,
                                   end=CLOCK.instant(end))
                    self.assertEqual(quantities(before.commit(plan)), expected)
                    self.assertEqual(quantities(before), (20, 0, 0))

        def test_partial_intervals_when_both_are_representable(self):
            book = ledger()
            whole = book.commit(request(book, split_power))
            cut = CLOCK.instant(5)
            first = book.commit(request(book, split_power, end=cut))
            second = first.commit(request(first, split_power, start=cut))
            self.assertEqual(quantities(first), (16, 1, 3))
            self.assertEqual(quantities(second), quantities(whole))

        def test_actual_reservation_and_atomic_refusal(self):
            check_claim(self, split_power)
            check_full_circuit(self, split_power)

        def test_source_domain_and_stricter_ledger_boundary(self):
            for bad in ((-1, 0.5), (8, 1.5), (True, 0.5), (8, float("nan"))):
                with self.assertRaises((ValueError, TypeError)):
                    split_power(*bad)
            self.assertEqual(split_power(8, 0.125), (1.0, 7.0))
            with self.assertRaisesRegex(ValueError, "whole joules"):
                request(ledger(), split_power, local_fraction=0.125)
            with self.assertRaisesRegex(ValueError, "inexact"):
                request(ledger(), split_power, power=10, local_fraction=0.1, end=CLOCK.instant(6))

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReferenceTests)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        prepare(Path(temporary))
        sys.path[:0] = [temporary, str(ROOT), str(ROOT / "tests")]
        sys.exit(0 if compare() else 1)
