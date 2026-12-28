"""C05e source distribution isolation and focused documentation references.

No wheel build or installation is claimed by this copy test. It exercises
stdlib-only use in a new interpreter outside the source checkout.
"""

import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]


class ActivityDistributionTests(unittest.TestCase):
    def test_isolated_source_copy_runs_without_site_packages(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            package = base / "lib"
            package.mkdir()
            shutil.copytree(ROOT / "noyau", package / "noyau", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            work = base / "work"
            work.mkdir()
            script = (
                "import sys; sys.path.insert(0, " + repr(str(package)) + "); "
                "from noyau.activities import Activity,ActivityDefinition,Stage; "
                "from noyau.activity_state import export_activity,restore_activity; "
                "from noyau.resource_activities import ResourceActivity,StageAction; "
                "from noyau.resource_actions import ResourceState,EffectRule; "
                "from noyau.commands import Accept; from noyau.contracts import StableId; "
                "from noyau.temporal import Clock; "
                "c=Clock(StableId('copy','time'),StableId('copy','epoch')); "
                "a=Activity(ActivityDefinition('x',c,[Stage('done',c.duration(10))])); "
                "a=a.commit(a.prepare_start()); a=a.commit(a.prepare_pause(at=c.instant(4))); "
                "a=restore_activity(export_activity(a)); a=a.commit(a.prepare_resume(at=c.instant(20))); "
                "a=a.commit(a.prepare_advance(c.instant(100))); assert a.finished_at.ticks==26; "
                "r=ResourceActivity(Activity(a.definition),ResourceState(None,{'n':0}), "
                "{'done':StageAction(rule=EffectRule('r',1,lambda d,p,s:Accept({'n':d['n']+1},None)))}); "
                "r=r.commit(r.prepare_start()); r=r.commit(r.prepare_advance(c.instant(10))); "
                "assert r.state.data=={'n':1}; assert r.activity.mode=='completed'; "
                "assert not any(n in sys.modules for n in ('tkinter','noyau.graphics','noyau.occupancy','noyau.networks')); "
                "assert not any('site-packages' in p for p in sys.path); "
                "print('isolated-activity-and-effect: OK')"
            )
            result = subprocess.run([sys.executable, "-I", "-S", "-c", script], cwd=work,
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("isolated-activity-and-effect: OK", result.stdout)

    def test_changed_documents_and_increment_links_resolve(self):
        paths = [ROOT / p for p in ("README.md", "docs/C05E_ACTIVITES_DANS_LE_TEMPS.md",
                                    "docs/PLAN_C05E_ET_SUITES.md", "docs/families/F06-processus.md")]
        for path in paths:
            content = path.read_text(encoding="utf-8")
            for link in re.findall(r"\]\(([^)]+)\)", content):
                if "://" in link or link.startswith(("mailto:", "#")):
                    continue
                target = path.parent / unquote(link.split("#", 1)[0])
                with self.subTest(path=path.name, link=link):
                    self.assertTrue(target.exists(), str(target))
        delta = json.loads((ROOT / "catalogue" / "c05e.json").read_text(encoding="utf-8"))
        for path in [delta["extends"], *delta["contracts"], *delta["tests"], *delta["evidence"],
                     *(cap["module"] for cap in delta["capabilities"].values())]:
            with self.subTest(path=path):
                self.assertTrue((ROOT / path).exists())
        self.assertEqual(delta["version"], __import__("noyau").__version__)


if __name__ == "__main__":
    unittest.main()
