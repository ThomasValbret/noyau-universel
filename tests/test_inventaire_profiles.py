"""Reserve profile checks: native isolated export and generic reuse."""
import ast
import json
import tempfile
import unittest
from pathlib import Path

from inventaire.f08_information.profile_access import (
    ROOT, entries, git_blob, literal_tables, stage_runtime, verified_sources,
)
from inventaire.f08_information.profils.lost_humanity_2155.export_catalogue import MANIFEST, export
from inventaire.examples.catalogue_scene_2155 import example


class ProfileAccess(unittest.TestCase):
    def test_explicit_world_selection(self):
        generic = entries()
        self.assertTrue(generic)
        self.assertTrue(all(x["universe"] is None for x in generic))
        self.assertEqual(entries(genre="medieval", universe="medieval"), generic)
        selected = entries(genre="science_fiction_spatiale", universe="lost_humanity_2155")
        self.assertTrue(any(x["universe"] == "lost_humanity_2155" for x in selected))
        self.assertEqual(entries(genre="medieval", universe="lost_humanity_2155"), generic)
        self.assertEqual(len({x["id"] for x in selected}), len(selected))
        for x in selected:
            self.assertTrue((ROOT / x["path"]).exists(), x["id"])

    def test_literal_only(self):
        code = b"raise RuntimeError('not executed')\nA = {'x': (1, 2)}\nA.update({'x': 3})\n"
        self.assertEqual(literal_tables(code, ("A",)), {"A": {"x": (1, 2)}})
        with self.assertRaises((ValueError, SyntaxError)):
            literal_tables(b"A = dict(x=1)", ("A",))

    def test_stage_and_refuse_changed_data(self):
        with tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as stage:
            root = Path(root)
            data = b"test"
            (root / "source.txt").write_bytes(data)
            manifest = {"schema": "reserve-profile/v1", "files": [
                {"source": "module/file.txt", "path": "source.txt",
                 "blob": git_blob(data), "runtime": True}]}
            stage_runtime(manifest, stage, root=root)
            self.assertEqual((Path(stage) / "module/file.txt").read_bytes(), data)
            (root / "source.txt").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                verified_sources(manifest, root=root)

    def test_traversal_refused(self):
        with tempfile.TemporaryDirectory() as root:
            manifest = {"schema": "reserve-profile/v1", "files": [
                {"source": "../outside", "path": "source.txt",
                 "blob": git_blob(b""), "runtime": True}]}
            with self.assertRaises(ValueError):
                verified_sources(manifest, root=root)


class NativeProfile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        cls.data = export()

    def test_exact_profile_and_sections(self):
        self.assertEqual(len(verified_sources(self.manifest)), 120)
        self.assertEqual(self.data["source_commit"], self.manifest["source_commit"])
        self.assertEqual(self.data["universe"], "lost_humanity_2155")
        native = self.data["native"]
        self.assertIn("tuile:reacteur", native["objects"])
        self.assertIn("cam_casque", native["physical_objects"])
        self.assertIn("acier", native["materials"])
        self.assertIn("dortoir", native["tiles"])
        self.assertIn("structure", native["piece_declarations"])
        self.assertIn("aviso", native["vehicle_models_3d"])
        self.assertIn("etudier", native["habitat_goals"])
        self.assertTrue(native["habitat_rooms"] and native["habitat_equipment"])
        json.dumps(self.data, allow_nan=False)

    def test_static_tables_without_game_import(self):
        import sys
        tables = self.data["initial_literal_tables"]
        self.assertIn("coeur", tables["anatomy"]["ANATOMIE"])
        self.assertIn("energie", tables["nutrition"]["NUTRIMENTS"])
        self.assertIn("loyal", tables["personality"]["TRAITS"])
        self.assertIn("partager", tables["social_reactions"]["ACTES"])
        self.assertIn("acier", tables["surface_palettes"]["MATERIAUX"])
        self.assertTrue(tables["sprite_palettes"]["TEINTS"])
        self.assertNotIn("chantier", sys.modules)
        self.assertNotIn("objets", sys.modules)

    def test_generic_scene_with_actual_content(self):
        r = example(self.data)
        self.assertFalse(r["reactor_available_without_knowledge"])
        self.assertTrue(r["reactor_available_with_declared_prerequisites"])
        self.assertEqual(r["scene"]["capacity"], self.data["native"]["tiles"]["dortoir"]["couchages"])
        self.assertEqual(r["scene"]["closed_gas_zones"], 2)
        self.assertEqual(r["scene"]["opened_gas_zones"], 1)
        self.assertAlmostEqual(r["scene"]["layer_mass_kg"],
                               .25 * .1 * self.data["native"]["materials"]["acier"]["densite"] * 1000)
