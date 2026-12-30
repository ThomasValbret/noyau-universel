"""Executable guide, isolated source, public-only consumer and optionality."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/C05P_ACTIONS_SITUEES.md"


def examples():
    return re.findall(r"^```python\s*\n(.*?)^```\s*$", GUIDE.read_text(encoding="utf-8"), re.M | re.S)


class ActionDocumentationTests(unittest.TestCase):
    def test_standalone_documented_example(self):
        self.assertEqual(len(examples()), 1)
        for code in examples():
            run = subprocess.run([sys.executable, "-S", "-c", code], cwd=ROOT,
                                 capture_output=True, text=True, timeout=30)
            self.assertEqual(run.returncode, 0, run.stderr)

    def test_source_copy_runs_without_site_packages_or_checkout(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary); library = base / "library"; work = base / "work"
            library.mkdir(); work.mkdir()
            shutil.copytree(ROOT / "noyau", library / "noyau", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            for code in examples():
                script = "import sys\nsys.path.insert(0," + repr(str(library)) + ")\n" + code
                script += "\nassert not any('site-packages' in p for p in sys.path)\n"
                run = subprocess.run([sys.executable, "-I", "-S", "-c", script], cwd=work,
                                     capture_output=True, text=True, timeout=30)
                self.assertEqual(run.returncode, 0, run.stderr)

    def test_public_json_is_consumed_without_runtime_or_authority(self):
        code = examples()[0] + "\nimport json\nprint(json.dumps({'menu': menu, 'feedback': action_feedback_document(result)}))\n"
        producer = subprocess.run([sys.executable, "-S", "-c", code], cwd=ROOT,
                                 capture_output=True, text=True, timeout=30)
        self.assertEqual(producer.returncode, 0, producer.stderr)
        script = """import json, sys
value = json.load(sys.stdin)
assert value['menu']['actions'][0]['priority'] == '5'
assert value['feedback'] == {'schema': 'noyau.action_feedback', 'version': 1, 'status': 'adopted'}
assert 'private-work' not in str(value)
assert not any(n == 'noyau' or n.startswith('noyau.') for n in sys.modules)
print('public-only-consumer: OK')
"""
        consumer = subprocess.run([sys.executable, "-I", "-S", "-c", script],
                                  input=producer.stdout, capture_output=True, text=True, timeout=30)
        self.assertEqual(consumer.returncode, 0, consumer.stderr)
        self.assertIn("public-only-consumer: OK", consumer.stdout)

    def test_actions_do_not_import_inspection_rendering_or_checkpoints(self):
        script = """import sys
import noyau.admission_actions
for name in ('noyau.admission_inspection', 'noyau.admission_visibility', 'noyau.situated_presentation',
             'noyau.condition_dispatch_state', 'noyau.assignment_state', 'noyau.graphics', 'tkinter'):
    assert name not in sys.modules, name
"""
        run = subprocess.run([sys.executable, "-S", "-c", script], cwd=ROOT,
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_historical_runtime_does_not_import_action_adapter(self):
        run = subprocess.run([sys.executable, "-S", "-c",
            "import sys; import noyau.condition_dispatch; assert 'noyau.admission_actions' not in sys.modules"],
            cwd=ROOT, capture_output=True, text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_manifest_and_local_document_links_resolve(self):
        record = json.loads((ROOT / "catalogue/c05p.json").read_text(encoding="utf-8"))
        self.assertEqual(record["operations"], ["priority", "withdraw", "cancel"])
        self.assertEqual(record["runtime_dependencies"], [])
        for key in ("guide", "plan", "receipt"):
            self.assertTrue((ROOT / record[key]).is_file())
        for name in ("docs/C05P_ACTIONS_SITUEES.md", "docs/PLAN_C05P_ET_SUITES.md", "docs/PLAN_C05O_ET_SUITES.md"):
            path = ROOT / name
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if "://" not in link and not link.startswith("#"):
                    self.assertTrue((path.parent / link.split("#")[0]).exists(), (name, link))


if __name__ == "__main__": unittest.main()
