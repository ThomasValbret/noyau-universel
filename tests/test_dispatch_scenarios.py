"""Executable consequence profiles and source distribution in fresh processes."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from examples.c05k_scenarios import treuil, priorites, prerequis

ROOT = Path(__file__).resolve().parents[1]


class DispatchScenarioTests(unittest.TestCase):
    def test_winch_choice_changes_time_and_material_consequences_not_past_progress(self):
        continuous = treuil("continuer")
        urgent = treuil("urgence")
        self.assertEqual((continuous["chantier_fini"], continuous["reparation_finie"]), (6, None))
        self.assertEqual((urgent["chantier_fini"], urgent["reparation_finie"]), (8, 3))
        self.assertEqual(continuous["stock"], {"bois": 6, "sections": 2, "reparations": 0})
        self.assertEqual(urgent["stock"], {"bois": 4, "sections": 2, "reparations": 1})
        for result in (continuous, urgent):
            self.assertEqual(result["matiere_reservee"], 0)
            self.assertTrue(result["treuil_libre"])
            self.assertEqual(result["consequences"]["journal"][0],
                             {"activite": "chantier", "jalon": "premiere", "tic": 1})
            self.assertTrue(result["consequences"]["chantier_termine"])
        self.assertFalse(continuous["consequences"]["moulin_repare"])
        self.assertTrue(urgent["consequences"]["moulin_repare"])

    def test_each_winch_branch_survives_restart_without_new_consequences(self):
        for choice in ("continuer", "urgence"):
            with self.subTest(choice=choice):
                self.assertEqual(treuil(choice, restart=True), treuil(choice))

    def test_policy_changes_who_misses_a_start_window(self):
        fifo = priorites("fifo")
        self.assertEqual(fifo["activites"]["urgent"], {"etat": "ready", "debut": None})
        self.assertEqual(fifo["trace"][1]["decisions"][0]["resultat"], "expired")
        for order in ("priority", "deadline"):
            result = priorites(order)
            self.assertEqual(result["activites"]["urgent"], {"etat": "completed", "debut": 0})
            self.assertEqual(result["activites"]["ordinaire"], {"etat": "completed", "debut": 2})

    def test_information_gate_and_actual_predecessor_completion_are_both_required(self):
        result = prerequis()
        self.assertEqual(result["activites"], {"inspection": {"debut": 1, "fin": 3},
                                              "ouvrir": {"debut": 3, "fin": 4},
                                              "independant": {"debut": 0, "fin": 1}})
        self.assertEqual([x["motif"] for x in result["trace"][0]["decisions"]],
                         ["dependency_pending", "gate_unknown", "allowed"])

    def test_command_line_profiles_are_executable(self):
        result = subprocess.run([sys.executable, "-m", "examples.c05k_scenarios", "--case", "all", "--restart"],
                                cwd=ROOT, check=True, capture_output=True, text=True)
        data = json.loads(result.stdout)
        self.assertEqual(len(data["treuil"]), 2)
        self.assertEqual(len(data["priorites"]), 3)
        self.assertIn("prerequis", data)

    def test_isolated_source_copy_runs_without_site_packages_or_checkout(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source"; source.mkdir()
            shutil.copytree(ROOT / "noyau", source / "noyau")
            shutil.copytree(ROOT / "examples", source / "examples")
            code = "import sys,json; sys.path.insert(0,sys.argv[1]); from examples.c05k_scenarios import treuil,priorites,prerequis; print(json.dumps([treuil('urgence',restart=True),priorites('fifo'),prerequis()]))"
            result = subprocess.run([sys.executable, "-I", "-S", "-c", code, str(source)],
                                    cwd=temp, check=True, capture_output=True, text=True)
            data = json.loads(result.stdout)
            self.assertEqual(data[0]["reparation_finie"], 3)
            self.assertEqual(data[2]["activites"]["ouvrir"]["fin"], 4)

    def test_second_interpreter_resumes_waiting_and_owned_means_from_file(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "source"; source.mkdir()
            shutil.copytree(ROOT / "noyau", source / "noyau")
            shutil.copytree(ROOT / "examples", source / "examples")
            path = Path(temp) / "checkpoint.json"
            write = """import sys,json
sys.path.insert(0,sys.argv[1])
from examples.c05k_scenarios import treuil_depart
from noyau.activity_dispatch_state import export_dispatch
d,trace=treuil_depart('urgence')
with open(sys.argv[2],'w',encoding='utf-8') as f: json.dump({'dispatch':export_dispatch(d),'trace':trace},f)
"""
            read = """import sys,json
sys.path.insert(0,sys.argv[1])
from examples.c05k_scenarios import treuil_fin,RULE
from noyau.activity_dispatch_state import restore_dispatch
with open(sys.argv[2],encoding='utf-8') as f: saved=json.load(f)
d=restore_dispatch(saved['dispatch'],rules=[RULE]).dispatch
print(json.dumps(treuil_fin(d,saved['trace'],'urgence')))
"""
            subprocess.run([sys.executable, "-I", "-S", "-c", write, str(source), str(path)], cwd=temp, check=True)
            result = subprocess.run([sys.executable, "-I", "-S", "-c", read, str(source), str(path)],
                                    cwd=temp, check=True, capture_output=True, text=True)
            self.assertEqual(json.loads(result.stdout), treuil("urgence"))
