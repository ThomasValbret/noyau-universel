"""Opt-in M8 comparison against pinned local Git objects from PR 43."""

from fractions import Fraction
from math import isclose
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "7787759c2c5a8730c58a19be151f544185358100"


def extract_reference(directory):
    for module in ("__init__", "numeric", "f05_reseaux/__init__", "f05_reseaux/atmosphere"):
        path = f"inventaire/{module}.py"
        data = subprocess.check_output(
            ["git", "--no-replace-objects", "cat-file", "blob", f"{REFERENCE}:{path}"], cwd=ROOT
        )
        output = directory / path
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)


def compare():
    from inventaire.f05_reseaux.atmosphere import partial_pressures
    from test_m8_pressure import check_dispatch, proposal, stock
    from test_m8_pressure_recovery import check_volume_change

    class ReferenceTests(unittest.TestCase):
        def test_independent_pressure_values_in_pa(self):
            for mass, volume, constant, temperature, expected in (
                (Fraction(1, 4), 2, 300, 300, 11250),
                (Fraction(1, 2), 2, 300, 300, 22500),
                (Fraction(7, 10), 3, 10, 1, Fraction(7, 3)),
                (0, 3, 10, 1, 0),
            ):
                with self.subTest(mass=mass, volume=volume):
                    pair = partial_pressures({"test-gas": float(mass)}, {"test-gas": constant},
                                             volume_m3=volume, temperature_k=temperature)
                    self.assertEqual(pair.keys(), {"test-gas"})
                    self.assertTrue(isclose(pair["test-gas"], float(expected),
                                            rel_tol=1e-14, abs_tol=0.0), pair)

        def test_real_provider_into_real_dispatch(self):
            for expected, params in (
                ("satisfied", {}),
                ("refused", {"grams": 500}),
                ("unknown", {"limit_pa": 11250}),
                ("expired", {"now": 4}),
                ("satisfied", {"grams": 0}),
            ):
                with self.subTest(expected=expected, params=params):
                    check_dispatch(self, partial_pressures, expected, **params)

        def test_volume_change_after_c05m_restore(self):
            for volume, pressure, status in ((1, 22500, "refused"), (3, 7500, "satisfied")):
                with self.subTest(volume=volume):
                    result = partial_pressures({"test-gas": 0.25}, {"test-gas": 300.0},
                                               volume_m3=volume, temperature_k=300.0)
                    self.assertTrue(isclose(result["test-gas"], pressure, rel_tol=1e-14), result)
                    check_volume_change(self, partial_pressures, volume, status)

        def test_profile_at_numeric_boundaries(self):
            snapshot = stock(2**53)
            for volume, temperature, expected in ((2**128, 2**-128, True),
                                                   (2**-128, 2**128, False)):
                self.assertIs(proposal(partial_pressures, snapshot=snapshot, volume_m3=volume,
                                       temperature_k=temperature).value, expected)

        def test_supplier_and_adapter_domains(self):
            with self.assertRaises(ValueError):
                partial_pressures({"test-gas": 0.25}, {}, volume_m3=2, temperature_k=300)
            with self.assertRaises(ValueError):
                partial_pressures({"test-gas": -1}, {"test-gas": 300}, volume_m3=2, temperature_k=300)
            with self.assertRaises(ValueError):
                proposal(partial_pressures, snapshot=stock(unit="kg"))

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReferenceTests)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        extract_reference(Path(temporary))
        sys.path[:0] = [temporary, str(ROOT), str(ROOT / "tests")]
        sys.exit(0 if compare() else 1)
