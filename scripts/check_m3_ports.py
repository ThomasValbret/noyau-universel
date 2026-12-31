"""Opt-in M3 comparison. Run with python3 -I -S from a checkout containing PR 43."""

from dataclasses import replace
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "f52fdb9126c4661080767ae91a6580c1d2a2fa03"


def prepare(directory):
    """Read the pinned reserve module and its imports from the local Git store."""
    for module in ("__init__", "numeric", "f02_espaces/__init__", "f02_espaces/vector3",
                   "f05_reseaux/__init__", "f05_reseaux/connection_geometry"):
        path = f"inventaire/{module}.py"
        data = subprocess.check_output(
            ["git", "--no-replace-objects", "cat-file", "blob", f"{REFERENCE}:{path}"], cwd=ROOT
        )
        output = directory / path
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(data)


def compare():
    from inventaire.f05_reseaux.connection_geometry import Port, compatible
    from examples.m3_ports import propose
    from noyau.networks import Demand
    from tests.test_m3_ports import BELT, GRAIN, check_allocation, check_stock_owner

    a = Port("hopper", "store", "grain", "output", (0, 0, 2), (1, 0, 0), "mill")
    b = Port("silo", "bin", "grain", "input", (3, 0, 1), (-1, 0, 0), "mill")

    def connect(first, second, one_way=True):
        return propose(replace(BELT, one_way=one_way), first, second, kind_a=GRAIN, kind_b=GRAIN,
                       compatible=compatible)

    class ReferenceTests(unittest.TestCase):
        def test_ordered_pairs_and_requested_directions(self):
            # Literal acceptance tables. Rows and columns both use the order below.
            modes = ("input", "output", "both")
            for one_way, rows in ((True, ("000", "101", "101")), (False, ("000", "000", "001"))):
                for i, left in enumerate(modes):
                    for j, right in enumerate(modes):
                        with self.subTest(one_way=one_way, left=left, right=right):
                            first, second = replace(a, direction=left), replace(b, direction=right)
                            if rows[i][j] == "0":
                                with self.assertRaisesRegex(ValueError, "incompatible"):
                                    connect(first, second, one_way)
                            else:
                                network = connect(first, second, one_way)
                                if one_way:
                                    check_allocation(self, network)
                                else:
                                    forward = network.allocate({"hopper": 9}, (Demand("fill", "silo", 8),))
                                    check = network.allocate({"silo": 9}, (Demand("back", "hopper", 8),))
                                    self.assertEqual(forward.through, {"belt": 6})
                                    self.assertEqual(check.through, {"belt": -6})
                                    self.assertEqual(check.delivered, {"back": 6})
                                    self.assertEqual(len(network.links), 1)

        def test_real_chain_and_stock_boundary(self):
            network = connect(a, b)
            check_allocation(self, network)
            check_stock_owner(self, network)

        def test_frame_identity_and_domain(self):
            for other in (replace(b, frame="yard"), replace(b, identity=a.identity),
                          replace(b, domain="oil")):
                with self.subTest(other=other):
                    self.assertIs(compatible(a, other), False)
                    with self.assertRaises(ValueError):
                        connect(a, other)

        def test_invalid_port(self):
            for change in (dict(direction="unknown"), dict(position=(0, float("inf"), 0)),
                           dict(orientation=(0, 0, 0))):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    replace(a, **change)

    suite = unittest.defaultTestLoader.loadTestsFromTestCase(ReferenceTests)
    return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        prepare(Path(temporary))
        sys.path[:0] = [temporary, str(ROOT)]
        sys.exit(0 if compare() else 1)
