"""Opt-in M5 comparison with the local Git objects of PR 43, outside CI."""

from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "764dade8c404430af7ff4dc1efd3a7284f4fdb1f"


def prepare(directory):
    for module in ("__init__", "numeric", "f02_espaces/__init__", "f02_espaces/cell_topology"):
        path = f"inventaire/{module}.py"
        data = subprocess.check_output(
            ["git", "--no-replace-objects", "cat-file", "blob", f"{REFERENCE}:{path}"], cwd=ROOT
        )
        output = directory / path
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)


def compare():
    from inventaire.f02_espaces.cell_topology import CellTopology, Interface
    from test_m5_path import A, B, C, D, DETOUR, GOAL, ORIGIN, check_detour, request

    barrier = Interface("partition", frozenset({"cart"}))

    class ReferenceTests(unittest.TestCase):
        def test_same_map_two_channels_and_reverse(self):
            topology = CellTopology(DETOUR, [(D, A, barrier)], cell_size=2)
            self.assertEqual(topology.path(A, D, "cart"), DETOUR)
            self.assertEqual(topology.path(D, A, "cart"), DETOUR[::-1])
            self.assertEqual(topology.path(A, D, "cable"), (A, D))
            cart = request(topology)
            check_detour(self, cart)
            back = request(topology, origin=GOAL, goal=ORIGIN)
            self.assertEqual([s.destination for s in back.steps],
                             [cart.steps[1].destination, cart.steps[0].destination, ORIGIN])
            direct = request(topology, channel="cable")
            self.assertEqual((direct.finish.ticks, direct.destination), (12, GOAL))
            check_detour(self, cart)

        def test_all_closures_of_a_square(self):
            # Bit zero closes the direct edge. Each other bit cuts the only detour.
            edges = ((A, D), (A, B), (B, C), (C, D))
            arrivals = (12, 16, 12, None, 12, None, 12, None,
                        12, None, 12, None, 12, None, 12, None)
            for mask, expected in enumerate(arrivals):
                with self.subTest(mask=mask):
                    walls = [(a, b, barrier) for i, (a, b) in enumerate(edges) if mask & (1 << i)]
                    plan = request(CellTopology(DETOUR, walls, cell_size=2))
                    self.assertEqual(None if plan is None else plan.finish.ticks, expected)

        def test_missing_cell_stationary_and_unknown(self):
            sparse = CellTopology([A, B, D], [(A, D, barrier)], cell_size=2)
            self.assertIsNone(request(sparse))
            self.assertEqual(request(sparse, goal=ORIGIN).steps, ())
            with self.assertRaises(ValueError):
                request(CellTopology([A], cell_size=2))

        def test_new_snapshot_does_not_change_old_forecast(self):
            previous = request(CellTopology(DETOUR, cell_size=2))
            revised = CellTopology(DETOUR, [(A, D, barrier)], cell_size=2)
            check_detour(self, request(revised))
            self.assertEqual(previous.finish.ticks, 12)
            self.assertEqual(previous.sample(previous.finish).position, GOAL)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReferenceTests)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        prepare(Path(temporary))
        sys.path[:0] = [temporary, str(ROOT), str(ROOT / "tests")]
        sys.exit(0 if compare() else 1)
