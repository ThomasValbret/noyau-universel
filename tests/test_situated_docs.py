"""Executable technical documentation and public-only distribution checks."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/C05O_PRESENTATION_SITUEE.md"


def examples():
    return re.findall(r"```python\n(.*?)\n```", GUIDE.read_text(encoding="utf-8"), re.S)


class SituatedDocumentationTests(unittest.TestCase):
    def test_examples_are_standalone(self):
        blocks = examples(); self.assertEqual(len(blocks), 2)
        for block in blocks:
            exec(compile(block, str(GUIDE), "exec"), {})

    def test_examples_in_isolated_source_copy(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td); shutil.copytree(ROOT / "noyau", root / "noyau")
            for block in examples():
                script = "import sys\nsys.path.insert(0, " + repr(str(root)) + ")\n" + block
                p = subprocess.run([sys.executable, "-I", "-S", "-c", script], cwd=root,
                                   capture_output=True, text=True, timeout=30)
                self.assertEqual(p.returncode, 0, p.stderr)

    def test_runtime_keeps_new_adapters_optional(self):
        script = "import sys; import noyau.condition_dispatch; assert 'noyau.admission_visibility' not in sys.modules; assert 'noyau.situated_presentation' not in sys.modules"
        p = subprocess.run([sys.executable, "-c", script], cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_projection_import_does_not_load_rendering_or_checkpoints(self):
        script = "import sys; import noyau.admission_visibility; assert 'noyau.situated_presentation' not in sys.modules; assert 'noyau.condition_dispatch_state' not in sys.modules; assert 'tkinter' not in sys.modules"
        p = subprocess.run([sys.executable, "-c", script], cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_manifest_and_local_links(self):
        manifest = json.loads((ROOT / "catalogue/c05o.json").read_text())
        for key in ("modules", "documentation", "tests", "receipts"):
            for name in manifest[key]: self.assertTrue((ROOT / name).is_file(), name)
        for name in manifest["documentation"]:
            path = ROOT / name
            for dest in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if "://" not in dest and not dest.startswith("#"):
                    self.assertTrue((path.parent / dest.split("#")[0]).exists(), dest)

    def test_public_export_is_the_same_in_another_process_without_runtime(self):
        # Only the public JSON crosses this boundary, never the trusted report.
        from test_admission_visibility import fixture, grant, view
        from noyau.admission_inspection import inspect_waiting
        from noyau.situated_presentation import export_situated
        o, _ = fixture(); r = inspect_waiting(o)
        public = export_situated(view(r, requests=[grant(r)]))
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "public.json"; path.write_text(json.dumps(public), encoding="utf-8")
            script = "import json,sys; p=json.load(open(sys.argv[1])); assert p['view']['requests'][0]['alias']=='Visible'; assert 'noyau' not in sys.modules; print(json.dumps(p, sort_keys=True))"
            p = subprocess.run([sys.executable, "-I", "-S", "-c", script, str(path)], cwd=td,
                               capture_output=True, text=True, timeout=30)
            self.assertEqual(p.returncode, 0, p.stderr); self.assertEqual(json.loads(p.stdout), public)
