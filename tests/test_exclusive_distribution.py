"""C05i edge transitions, documentation and isolated source distribution."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from noyau.activities import ActivityDefinition, Stage
from noyau.contracts import ContractError
from noyau.resource_actions import EffectRule
from test_exclusive_activities import equipped, add, apply, mid
from test_activity_group import quantity

ROOT = Path(__file__).parents[1]


class ExclusiveDistributionContracts(unittest.TestCase):
    def test_multiple_zero_duration_fixed_stages_release_one_bundle_once(self):
        g = equipped()
        d = ActivityDefinition("zero-fixed", g.group.clock,
                               [Stage(str(i), g.group.clock.duration(0)) for i in range(3)])
        g, p = apply(g, "add", "A", d, means=[mid(0), mid(1)])
        h = p.handle
        g, p = apply(g, "start", h)
        self.assertEqual(len(p.events), 3)
        self.assertEqual(p.released, (p.acquired,))
        self.assertEqual(g.read(h).mode, "completed")
        self.assertEqual(dict(g.means.leases), {})
        self.assertTrue(g.means.read(mid(0)).available)
        self.assertTrue(g.means.read(mid(1)).available)

    def test_effect_exception_does_not_publish_a_tentative_acquisition(self):
        def invalid(data, payload, cost):
            data["unpublished"] = True
            raise ContractError("test_abort", "No candidate may be adopted")
        g, h = add(equipped(), "A", (0, 3), means=(0, 1),
                   rule=EffectRule("invalid", 1, invalid))
        before_state, before_means = g.state, g.means
        with self.assertRaises(ContractError) as error:
            g.prepare_start(h)
        self.assertEqual(error.exception.code, "test_abort")
        self.assertIs(g.state, before_state)
        self.assertIs(g.means, before_means)
        self.assertEqual(g.state.resources.reserved("source"), 0)
        self.assertEqual(quantity(g), 40)
        self.assertEqual(quantity(g, "product"), 0)
        self.assertEqual(g.read(h).mode, "ready")
        self.assertEqual(dict(g.leases), {})
        self.assertTrue(g.means.read(mid(0)).available)
        self.assertTrue(g.means.read(mid(1)).available)

    def test_noop_availability_keeps_existing_preparation_valid(self):
        g, h = add(equipped(), "A")
        pending = g.prepare_start(h)
        same = g.commit(g.prepare_means(g.means.prepare_enabled(mid(0), True)))
        self.assertIs(same, g)
        live = same.commit(pending)
        self.assertFalse(live.means.read(mid(0)).available)
        self.assertEqual(live.read(h).mode, "running")

    def test_increment_manifest_and_document_links(self):
        import noyau
        record = json.loads((ROOT / "catalogue/c05i.json").read_text(encoding="utf-8"))
        self.assertEqual(record["version"], noyau.__version__)
        for field in ("contracts", "tests", "evidence"):
            for path in record[field]:
                self.assertTrue((ROOT / path).is_file(), path)
        for capability in record["capabilities"].values():
            self.assertTrue((ROOT / capability["module"]).is_file())
        path = ROOT / "docs/C05I_MOYENS_EXCLUSIFS.md"
        text = path.read_text(encoding="utf-8")
        for link in re.findall(r"\]\(([^)]+)\)", text):
            if "://" not in link and not link.startswith("#"):
                self.assertTrue((path.parent / link.split("#", 1)[0]).is_file(), link)

    def test_source_copy_runs_new_examples_outside_checkout_without_site_packages(self):
        text = (ROOT / "docs/C05I_MOYENS_EXCLUSIFS.md").read_text(encoding="utf-8")
        blocks = re.findall(r"```python\n(.*?)```", text, re.S)
        self.assertEqual(len(blocks), 3)
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            package = base / "package"
            outside = base / "outside"
            outside.mkdir()
            shutil.copytree(ROOT / "noyau", package / "noyau",
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            script = "import sys\nsys.path.insert(0, " + repr(str(package)) + ")\n"
            for index, code in enumerate(blocks):
                script += "exec(compile(" + repr(code) + ", 'example-" + str(index) + "', 'exec'), {})\n"
            script += "assert 'tkinter' not in sys.modules\n"
            script += "assert 'noyau.activity_group_state' not in sys.modules\n"
            script += "assert 'noyau.graphics' not in sys.modules\n"
            result = subprocess.run([sys.executable, "-I", "-S", "-c", script],
                                    cwd=outside, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
