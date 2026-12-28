"""Executable C05f guide, source isolation and navigable release metadata."""

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/C05F_COORDINATION_ACTIVITES.md"


class ActivityGroupDocumentationTests(unittest.TestCase):
    def test_three_standalone_examples(self):
        examples = re.findall(r"^```python\s*\n(.*?)^```\s*$", GUIDE.read_text(encoding="utf-8"), re.M | re.S)
        self.assertEqual(len(examples), 3)
        for index, code in enumerate(examples):
            with self.subTest(example=index + 1):
                run = subprocess.run([sys.executable, "-S", "-c", code], cwd=ROOT,
                                     capture_output=True, text=True, timeout=30)
                self.assertEqual(run.returncode, 0, run.stderr)

    def test_source_copy_runs_without_site_packages_or_checkout(self):
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            library, work = base / "library", base / "work"
            library.mkdir()
            work.mkdir()
            shutil.copytree(ROOT / "noyau", library / "noyau",
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            script = (
                "import sys; sys.path.insert(0," + repr(str(library)) + "); "
                "from noyau.activities import ActivityDefinition,Stage; "
                "from noyau.activity_group import ActivityGroup; "
                "from noyau.resource_actions import ResourceState,EffectRule; "
                "from noyau.resource_activities import StageAction; "
                "from noyau.commands import Accept; from noyau.contracts import StableId; "
                "from noyau.temporal import Clock; "
                "c=Clock(StableId('copy','time'),StableId('copy','epoch')); "
                "g=ActivityGroup(c,ResourceState(None,{'n':0})); "
                "d=ActivityDefinition('x',c,[Stage('done',c.duration(10))]); "
                "a=StageAction(rule=EffectRule('r',1,lambda d,p,s:Accept({'n':d['n']+1},None))); "
                "p=g.prepare_add('a',d,{'done':a}); g=g.commit(p); h=p.handle; "
                "g=g.commit(g.prepare_start(h)); g=g.commit(g.prepare_advance(c.instant(4))); "
                "g=g.commit(g.prepare_pause(h)); g=g.commit(g.prepare_advance(c.instant(20))); "
                "g=g.commit(g.prepare_resume(h)); g=g.commit(g.prepare_advance(c.instant(100))); "
                "assert g.read(h).finished_at.ticks==26; assert g.state.data=={'n':1}; "
                "assert not any(n in sys.modules for n in ('tkinter','noyau.graphics','noyau.occupancy','noyau.networks')); "
                "assert not any('site-packages' in p for p in sys.path); "
                "print('isolated-group: OK')"
            )
            result = subprocess.run([sys.executable, "-I", "-S", "-c", script], cwd=work,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("isolated-group: OK", result.stdout)

    def test_document_and_catalogue_references_exist(self):
        for name in ("README.md", "docs/C05F_COORDINATION_ACTIVITES.md",
                     "docs/PLAN_C05E_ET_SUITES.md", "docs/families/F14-resolution.md"):
            path = ROOT / name
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if "://" in link or link.startswith(("mailto:", "#")):
                    continue
                target = path.parent / unquote(link.split("#", 1)[0])
                with self.subTest(document=name, link=link):
                    self.assertTrue(target.exists())
        record = json.loads((ROOT / "catalogue/c05f.json").read_text(encoding="utf-8"))
        for name in [record["extends"], *record["contracts"], *record["tests"], *record["evidence"],
                     *(item["module"] for item in record["capabilities"].values())]:
            with self.subTest(reference=name):
                self.assertTrue((ROOT / name).is_file())

    def test_package_and_current_catalogue_versions_agree(self):
        import noyau
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        catalogue = json.loads((ROOT / "catalogue/c05f.json").read_text(encoding="utf-8"))
        self.assertEqual(project["project"]["version"], noyau.__version__)
        self.assertEqual(catalogue["version"], noyau.__version__)
        self.assertEqual(project["project"]["dependencies"], [])


if __name__ == "__main__":
    unittest.main()
