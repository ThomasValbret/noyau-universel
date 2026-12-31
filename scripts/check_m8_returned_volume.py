"""Opt-in M8 return-to-volume check against the pinned provider of PR 43."""

from math import isclose
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[1]


def compare():
    from inventaire.f05_reseaux.atmosphere import partial_pressures
    from test_m8_returned_volume import check_returned_volume

    class ReferenceTest(unittest.TestCase):
        def test_returned_volume_requires_the_new_reference(self):
            for volume, expected in ((2, 11250), (1, 22500)):
                pressure = partial_pressures({"test-gas": 0.25}, {"test-gas": 300},
                                             volume_m3=volume, temperature_k=300)
                self.assertTrue(isclose(pressure["test-gas"], expected, rel_tol=1e-14), pressure)
            check_returned_volume(self, partial_pressures)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReferenceTest)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.path[:0] = [str(ROOT / "scripts"), str(ROOT), str(ROOT / "tests")]
    from check_m8_pressure import extract_reference

    with TemporaryDirectory() as temporary:
        extract_reference(Path(temporary))
        sys.path.insert(0, temporary)
        sys.exit(0 if compare() else 1)
