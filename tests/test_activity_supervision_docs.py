"""Documented source example, isolation and optional import boundaries."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def expected():
    common = {"at": "2", "raw": 8, "products": 1}
    return {"continue": dict(common, mode="running", reserved=4, means_held=True),
            "pause": dict(common, mode="paused", reserved=4, means_held=True),
            "cancel": dict(common, mode="cancelled", reserved=0, means_held=False)}


class SupervisionDocumentationTests(unittest.TestCase):
    def test_documented_example_runs_standalone(self):
        result = subprocess.run([sys.executable, "-S", "-m", "examples.supervised_work"],
                                cwd=ROOT, capture_output=True, text=True, timeout=30, check=True)
        self.assertEqual(json.loads(result.stdout), expected())

    def test_source_copy_runs_without_checkout_or_site_packages(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            shutil.copytree(ROOT / "noyau", path / "noyau", ignore=shutil.ignore_patterns("__pycache__"))
            (path / "examples").mkdir()
            shutil.copyfile(ROOT / "examples/supervised_work.py", path / "examples/supervised_work.py")
            code = "import runpy,sys;sys.path.insert(0,sys.argv[1]);runpy.run_module('examples.supervised_work',run_name='__main__')"
            result = subprocess.run([sys.executable, "-I", "-S", "-c", code, str(path)], cwd=path,
                                    capture_output=True, text=True, timeout=30, check=True)
            self.assertEqual(json.loads(result.stdout), expected())

    def test_supervisor_does_not_load_checkpoint_presentation_or_notice_delivery(self):
        code = """import sys
import noyau.activity_supervision
for name in ('noyau.condition_dispatch_state', 'noyau.condition_notices',
             'noyau.information_delivery', 'noyau.admission_visibility',
             'noyau.admission_actions', 'noyau.situated_presentation', 'tkinter'):
    assert name not in sys.modules, name
"""
        subprocess.run([sys.executable, "-S", "-c", code], cwd=ROOT,
                       capture_output=True, text=True, timeout=30, check=True)

    def test_historical_runtime_does_not_import_supervisor(self):
        code = "import sys;import noyau.condition_dispatch;assert 'noyau.activity_supervision' not in sys.modules"
        subprocess.run([sys.executable, "-S", "-c", code], cwd=ROOT,
                       capture_output=True, text=True, timeout=30, check=True)

    def test_manifest_and_local_document_links_resolve(self):
        manifest = json.loads((ROOT / "catalogue/c05r.json").read_text())
        self.assertEqual(manifest["increment"], "C05r")
        for key in ("guide", "plan", "receipt", "example"):
            self.assertTrue((ROOT / manifest[key]).is_file(), key)
        for relative in (manifest["guide"], manifest["plan"], "docs/PLAN_C05Q_ET_SUITES.md"):
            path = ROOT / relative
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text()):
                if "://" in link or link.startswith("#"): continue
                self.assertTrue((path.parent / link.split("#")[0]).exists(), (relative, link))


if __name__ == "__main__":
    unittest.main()
