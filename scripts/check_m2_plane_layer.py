"""Opt-in M2 comparison. Run with python3 -I -S from a checkout containing PR 43."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "9194b1f6ef55225f1f4153ddf643510cf8f3d757"


def prepare(directory):
    """Materialize only the four pinned files needed by the reference."""
    for module in ("__init__", "numeric", "f03_matiere/__init__", "f03_matiere/material_geometry"):
        path = f"inventaire/{module}.py"
        data = subprocess.check_output(
            ["git", "--no-replace-objects", "cat-file", "blob", f"{REFERENCE}:{path}"], cwd=ROOT
        )
        output = directory / path
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)


def compare():
    from inventaire.f03_matiere.material_geometry import PlaneLayer
    from tests.test_m2_plane_layer import CASES, report
    from examples.m2_plane_layer import GRAM, example, sid
    from noyau.values import Quantity

    class ReferenceTests(unittest.TestCase):
        def test_independent_vectors_through_c02b(self):
            for area, opening, thickness, density, fittings, grams in CASES:
                with self.subTest(area=area, opening=opening, fittings=fittings):
                    layer = PlaneLayer(area, thickness, density, opening, fittings)
                    before = layer.mass_kg
                    self.assertEqual(report(layer).total, Quantity(grams, GRAM))
                    self.assertEqual(report(layer).total, Quantity(grams, GRAM))
                    self.assertEqual(layer.mass_kg, before)

        def test_one_hinge(self):
            bare = PlaneLayer(1.5, 0.012, 700, opening_m2=0.25)
            inclusive = PlaneLayer(1.5, 0.012, 700, opening_m2=0.25, fittings_kg=0.25)
            hinge = example().component(sid("hinge"))
            self.assertEqual(report(bare, hinge).total, Quantity(10750, GRAM))
            self.assertEqual(report(bare, hinge).total, report(inclusive).total)
            with self.assertRaisesRegex(ValueError, "fittings"):
                report(inclusive, hinge)

        def test_source_domain_and_overflow(self):
            for args in ((1, 0, 1), (1, 1, -1), (1, 1, 1, 2), (1, 1, 1, 0, -1),
                         (sys.float_info.max, 2, 1)):
                with self.subTest(args=args), self.assertRaises(ValueError):
                    PlaneLayer(*args)

        def test_finite_source_outside_adapter_profile(self):
            for layer in (PlaneLayer(1, 0.0005, 1), PlaneLayer(1e-250, 1e-250, 1),
                          PlaneLayer(1, 1, 2**42)):
                with self.subTest(layer=layer), self.assertRaises(ValueError):
                    report(layer)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReferenceTests)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        prepare(Path(temporary))
        sys.path[:0] = [temporary, str(ROOT)]
        sys.exit(0 if compare() else 1)
