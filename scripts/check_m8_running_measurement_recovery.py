"""Opt-in M8 check of an ongoing measurement with the pinned provider of PR 43."""

from math import isclose
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]


def compare():
    from inventaire.f05_reseaux.atmosphere import partial_pressures
    from test_m8_running_measurement_recovery import check_running_measurement_recovery

    class ReferenceTest(unittest.TestCase):
        def test_reload_preserves_the_measurement_lease_and_reservation(self):
            pressure = partial_pressures({"test-gas": 0.25}, {"test-gas": 300},
                                         volume_m3=2, temperature_k=300)
            self.assertTrue(isclose(pressure["test-gas"], 11250, rel_tol=1e-14), pressure)
            check_running_measurement_recovery(self, partial_pressures)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReferenceTest)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.path[:0] = [str(ROOT / "scripts"), str(ROOT), str(ROOT / "tests")]
    from check_m8_pressure import extract_reference

    with TemporaryDirectory() as temporary:
        extract_reference(Path(temporary))
        sys.path.insert(0, temporary)
        sys.exit(0 if compare() else 1)
