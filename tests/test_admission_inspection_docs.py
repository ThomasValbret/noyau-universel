"""Executable integration recipes and isolated, optional presentation."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from dataclasses import fields, is_dataclass
from unittest.mock import patch

from noyau.admission_inspection import inspect_waiting, inspect_plan, adopt_with_inspection, is_current
from noyau.admission_presentation import inspection_document, render_inspection
from noyau.activity_dispatch import DispatchPolicy, ActivityDispatch, DispatchTicket
from noyau.assignment_dispatch import AssignmentQueue
from noyau.condition_dispatch import ConditionedAssignments
from noyau.conditions import ConditionTicket
from noyau.activity_group import ActivityHandle
from noyau.contracts import INT64_MAX
from condition_support import owner, evidence, adopt, enqueue, advance

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/C05N_INSPECTION_CAUSALE.md"


def examples():
    return re.findall(r"```python\n(.*?)```", GUIDE.read_text(encoding="utf-8"), re.S)


def run(code, root, cwd):
    script = f"import sys; sys.path.insert(0, {str(root)!r})\n" + code
    return subprocess.run([sys.executable, "-I", "-S", "-c", script], cwd=cwd,
                          check=True, capture_output=True, text=True, timeout=60)


class InspectionDocumentationTests(unittest.TestCase):
    def test_examples_are_standalone(self):
        blocks = examples(); self.assertEqual(len(blocks), 2)
        for block in blocks:
            exec(compile(block, str(GUIDE), "exec"), {"__name__": "__example__"})

    def test_examples_run_from_isolated_source_copy_without_site_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "source"; target.mkdir()
            shutil.copytree(ROOT / "noyau", target / "noyau", ignore=shutil.ignore_patterns("__pycache__"))
            for block in examples():
                run(block + "\nprint('C05N_ISOLATED_OK')", target, tmp)

    def test_two_processes_rebuild_equal_reading_without_replaying_admission(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "source"; target.mkdir()
            shutil.copytree(ROOT / "noyau", target / "noyau", ignore=shutil.ignore_patterns("__pycache__"))
            save = Path(tmp) / "save.json"; report = Path(tmp) / "report.json"
            first = examples()[1] + f"\nimport json\nfrom pathlib import Path\nPath({str(save)!r}).write_text(json.dumps(export_conditioned(owner)))\nPath({str(report)!r}).write_text(json.dumps(inspection_document(reading)))\n"
            run(first, target, tmp)
            second = f'''import json
from pathlib import Path
from noyau.condition_dispatch_state import restore_conditioned
from noyau.admission_inspection import inspect_waiting, inspect_plan
from noyau.admission_presentation import inspection_document
from noyau.assignment_dispatch import AssignmentQueue
from unittest.mock import patch
with patch.object(AssignmentQueue, "prepare_dispatch", side_effect=AssertionError("dispatch")):
    owner = restore_conditioned(json.loads(Path({str(save)!r}).read_text())).owner
    report = inspect_waiting(owner)
    assert inspection_document(report) == json.loads(Path({str(report)!r}).read_text())
    assert report.conditions[0].status == "expired"
    assert report.rows[0].status == "waiting"
assert inspect_plan(owner.prepare_dispatch()).rows[0].reason == "gate_unknown"
print("C05N_PROCESS_OK")
'''
            self.assertIn("C05N_PROCESS_OK", run(second, target, tmp).stdout)

    def test_imports_keep_presentation_checkpoints_notices_and_graphics_optional(self):
        code = '''import sys
import noyau.admission_inspection
for name in ("noyau.admission_presentation", "noyau.condition_notices", "noyau.condition_state",
             "noyau.condition_dispatch_state", "noyau.activity_dispatch_state", "tkinter",
             "noyau.graphics_tk", "noyau.information_delivery"):
    assert name not in sys.modules, name
'''
        with tempfile.TemporaryDirectory() as tmp:
            run(code, ROOT, tmp)

    def test_new_document_and_catalogue_links_resolve(self):
        for name in ("C05N_INSPECTION_CAUSALE.md", "PLAN_C05N_ET_SUITES.md"):
            path = ROOT / "docs" / name
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if "://" not in link:
                    self.assertTrue((path.parent / link.split("#")[0]).exists(), link)
        value = json.loads((ROOT / "catalogue/c05n.json").read_text(encoding="utf-8"))
        for field in ("contracts", "tests", "evidence"):
            for name in value[field]: self.assertTrue((ROOT / name).exists(), name)

    def test_report_graph_does_not_retain_owner_rule_or_ticket(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"], gates=["g"])
        o = adopt(o, "record", evidence(o.conditions))
        view = inspect_plan(o.prepare_dispatch())
        forbidden = (ActivityDispatch, AssignmentQueue, ConditionedAssignments,
                     DispatchTicket, ConditionTicket, ActivityHandle)
        def visit(value):
            self.assertNotIn(type(value), forbidden)
            self.assertFalse(callable(value))
            if is_dataclass(value):
                for f in fields(value): visit(getattr(value, f.name))
            elif type(value) is tuple:
                for x in value: visit(x)
        visit(view)

    def test_export_failure_preserves_read_and_adoptability(self):
        o, hs = owner(names=("A",)); o, _ = enqueue(o, hs["A"])
        p = o.prepare_dispatch(); view = inspect_waiting(o)
        with patch("noyau.codec.dumps", side_effect=ValueError("budget")):
            with self.assertRaises(ValueError): inspection_document(view)
            render_inspection(view)
            result = adopt_with_inspection(o, p)
        self.assertIs(result.owner, p.result)
        self.assertTrue(is_current(view, o))

    def test_large_derived_priority_is_exported_exactly_without_json_number_loss(self):
        o, hs = owner(names=("A",), policy=DispatchPolicy("priority", "bypass", aging_ticks=1))
        o, _ = enqueue(o, hs["A"], priority=INT64_MAX)
        o = advance(o, INT64_MAX)
        document = inspection_document(inspect_waiting(o))
        self.assertEqual(document["report"]["rows"][0]["effective_priority"], str(2 * INT64_MAX))
        self.assertEqual(document["report"]["rows"][0]["waiting_ticks"], str(INT64_MAX))

    def test_terminal_quoting_does_not_treat_identifiers_as_markup(self):
        name = 'A"\\<b>'
        o, hs = owner(names=(name,)); o, _ = enqueue(o, hs[name])
        text = render_inspection(inspect_waiting(o))
        self.assertIn(json.dumps(name, ensure_ascii=True), text)
        self.assertEqual(o.group.read(hs[name]).mode, "ready")
