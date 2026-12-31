"""Executable guide, isolated consumers and import boundaries for C05s."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def run_python(code, *, root=ROOT, stdin=None):
    return subprocess.run([sys.executable, "-I", "-S", "-c",
        f"import sys; sys.path.insert(0, {str(root)!r});\n" + code],
        cwd=tempfile.gettempdir(), input=stdin, text=True, capture_output=True, check=True, timeout=40)


def check_example(test, data):
    test.assertEqual((data["expiry"]["at"], data["expiry"]["mode"], data["expiry"]["products"]),
                     ("2", "paused", 1))
    test.assertEqual(data["expiry"]["reason"], "supervision")
    test.assertFalse(data["expiry"]["complete"])
    test.assertEqual((data["zero_future_budget"]["at"], data["zero_future_budget"]["reason"]),
                     ("1", "frontier_budget"))
    test.assertEqual(data["external_handoff"]["mode"], "running")
    test.assertTrue(data["external_handoff"]["supervision_pending"])
    final = data["after_explicit_renewal"]
    test.assertEqual((final["at"], final["mode"], final["raw"], final["products"],
                      final["reserved"], final["means_held"], final["new_events"]),
                     ("8", "completed", 6, 2, 0, False, 1))
    test.assertTrue(final["complete"])


class ProgressDocumentationTests(unittest.TestCase):
    def test_documented_example_runs_standalone(self):
        run = subprocess.run([sys.executable, "-m", "examples.bounded_supervision"],
            cwd=ROOT, text=True, capture_output=True, check=True, timeout=40)
        check_example(self, json.loads(run.stdout))

    def test_source_copy_runs_without_tests_checkout_or_site_packages(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "source"; root.mkdir()
            shutil.copytree(ROOT / "noyau", root / "noyau", ignore=shutil.ignore_patterns("__pycache__"))
            (root / "examples").mkdir()
            for name in ("supervised_work.py", "bounded_supervision.py"):
                shutil.copyfile(ROOT / "examples" / name, root / "examples" / name)
            result = run_python("import runpy; runpy.run_module('examples.bounded_supervision', run_name='__main__')", root=root)
            check_example(self, json.loads(result.stdout))

    def test_guide_python_block_is_executable(self):
        text = (ROOT / "docs/C05S_PROGRESSION_SUPERVISEE.md").read_text(encoding="utf-8")
        blocks = re.findall(r"```python\n(.*?)```", text, re.S)
        self.assertEqual(len(blocks), 1)
        for block in blocks:
            run_python(block)

    def test_manifest_and_local_document_links_resolve(self):
        manifest = json.loads((ROOT / "catalogue/c05s.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["increment"], "C05s")
        for key in ("modules", "documents", "examples", "tests"):
            for path in manifest[key]: self.assertTrue((ROOT / path).is_file(), path)
        self.assertTrue((ROOT / manifest["receipt"]).is_file())
        for name in ("C05S_PROGRESSION_SUPERVISEE.md", "PLAN_C05S_ET_SUITES.md"):
            doc = ROOT / "docs" / name
            for link in re.findall(r"\[[^\]]+\]\(([^)]+)\)", doc.read_text(encoding="utf-8")):
                if "://" not in link:
                    self.assertTrue((doc.parent / link.split("#")[0]).is_file(), link)

    def test_import_keeps_checkpoints_delivery_and_presentation_optional(self):
        run_python("import noyau.supervised_progress\n"
                   "for name in ('noyau.condition_dispatch_state', 'noyau.information_delivery', "
                   "'noyau.admission_visibility', 'noyau.graphics_view'):\n"
                   "    assert name not in sys.modules, name\n")

    def test_historical_runtime_does_not_load_progression(self):
        run_python("import noyau.condition_dispatch; assert 'noyau.supervised_progress' not in sys.modules")

    def test_second_interpreter_restores_reached_handoff_not_requested_target(self):
        first = run_python("from examples.supervised_work import make_owner\n"
            "from noyau.activity_supervision import WorkGuard, SupervisionPolicy\n"
            "from noyau.supervised_progress import *\n"
            "from noyau.condition_dispatch_state import export_conditioned\n"
            "import json\n"
            "o,h=make_owner(); c=o.conditions.clock; p=SupervisionPolicy([WorkGuard(h,['g'],'cancel','pause')])\n"
            "q=ProgressRequest(c.instant(8), ExternalBoundary('input',c.instant(2)))\n"
            "plan=prepare_progress(o,p,q); assert plan.accepted and plan.reason=='external'\n"
            "result=adopt_progress(o,plan,policy=p,request=q)\n"
            "print(json.dumps(export_conditioned(result)))\n")
        second = run_python("import json\n"
            "from noyau.condition_dispatch_state import restore_conditioned\n"
            "from noyau.activity_supervision import WorkGuard, SupervisionPolicy\n"
            "from noyau.supervised_progress import *\n"
            "from examples.supervised_work import snapshot\n"
            "loaded=restore_conditioned(json.loads(sys.stdin.read())); o=loaded.owner; h=loaded.handles['A']\n"
            "assert o.now.ticks==2\n"
            "p=SupervisionPolicy([WorkGuard(h,['g'],'cancel','pause')]); q=ProgressRequest(o.conditions.clock.instant(8))\n"
            "plan=prepare_progress(o,p,q); assert plan.accepted and plan.reason=='supervision'\n"
            "print(json.dumps(snapshot(adopt_progress(o,plan,policy=p,request=q),h)))\n", stdin=first.stdout)
        self.assertEqual(json.loads(second.stdout),
                         {"at":"2", "mode":"paused", "raw":8, "products":1, "reserved":4, "means_held":True})


if __name__ == "__main__":
    unittest.main()
