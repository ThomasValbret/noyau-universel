"""Distribution and executable abstract examples; no timing benchmark."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from noyau import __version__

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/C05L_AFFECTATIONS_ALTERNATIVES.md"

WRITER = '''
import json
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.assignments import AssignmentOption, AssignmentOptions
from noyau.assignment_state import export_assignments
from noyau.contracts import StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import Recipe, ResourcePort
clock = Clock(StableId("dist", "clock"), StableId("dist", "epoch"))
m0, m1 = StableId("dist", "m0"), StableId("dist", "m1")
stock = StockBook([ResourceKind("raw", "u"), ResourceKind("piece", "u")],
                  [StockBin("raw", "raw", 10, 10), StockBin("piece", "piece", 0, 10)])
g = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(ReservationBook(stock), None)),
                           ExclusiveBook([ReusableMeans(m0), ReusableMeans(m1)]))
recipe = Recipe("convert", 1, [ResourcePort("in", "raw", 2)], [ResourcePort("out", "piece", 1)])
action = StageAction(recipe, {"in": "raw", "out": "piece"}, funding="reserved")
handles = {}
for name, durations in (("A", (2, 2)), ("B", (1,))):
    definition = ActivityDefinition(name, clock, [Stage(str(i), clock.duration(n)) for i, n in enumerate(durations)])
    p = g.prepare_add(name, definition, {s.id: action for s in definition.stages}, means=[m0],
                      claims=[Claim("raw", 2 * len(durations))])
    assert p.accepted
    g, handles[name] = g.commit(p), p.handle
q = AssignmentQueue(ActivityDispatch(g, DispatchPolicy("fifo", "bypass")))
for name in ("A", "B"):
    p = q.prepare_enqueue(handles[name], AssignmentOptions([AssignmentOption("chosen", [m1])]))
    assert p.accepted
    q = q.commit(p)
q = q.commit(q.prepare_dispatch())
p = q.dispatch.prepare_group(q.group.prepare_advance(clock.instant(2)))
q = q.commit(q.prepare_update(p))
assert q.group.state.resources.stock.bin("piece").quantity == 1
assert q.group.state.resources.stock.bin("raw").quantity == 8
assert "B" in q.offers
with open(sys.argv[2], "w", encoding="utf-8") as out:
    json.dump(export_assignments(q), out)
'''

READER = '''
import json
from noyau.assignment_state import restore_assignments
with open(sys.argv[2], encoding="utf-8") as source:
    restored = restore_assignments(json.load(source))
q = restored.queue
clock = q.group.group.clock
assert q.group.state.resources.stock.bin("piece").quantity == 1
assert q.group.state.resources.stock.bin("raw").quantity == 8
assert q.group.means.read(q.group.requirements["A"].means[0]).ticket.holder == "A"
p = q.dispatch.prepare_group(q.group.prepare_advance(clock.instant(4)))
q = q.commit(q.prepare_update(p)); q = q.commit(q.prepare_dispatch())
assert q.group.read(restored.handles["B"]).started_at.ticks == 4
p = q.dispatch.prepare_group(q.group.prepare_advance(clock.instant(5)))
q = q.commit(q.prepare_update(p))
assert q.group.state.resources.stock.bin("piece").quantity == 3
assert q.group.state.resources.stock.bin("raw").quantity == 4
assert q.group.means.leases == {}
assert q.offers == {}
'''


class AssignmentDocumentationTests(unittest.TestCase):
    def examples(self):
        blocks = re.findall(r"```python\n(.*?)\n```", GUIDE.read_text(encoding="utf-8"), re.S)
        self.assertEqual(len(blocks), 2)
        return blocks

    def test_examples_are_standalone(self):
        for block in self.examples():
            exec(compile(block, str(GUIDE), "exec"), {"__name__": "__guide__"})

    def test_isolated_source_copy_runs_examples_without_site_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ROOT / "noyau", Path(tmp) / "noyau")
            for block in self.examples():
                script = "import sys; sys.path.insert(0, sys.argv[1]);\n" + block
                p = subprocess.run([sys.executable, "-I", "-S", "-c", script, tmp], cwd=tmp,
                                    capture_output=True, text=True, timeout=30)
                self.assertEqual(p.returncode, 0, p.stderr)

    def test_two_processes_preserve_choices_costs_waiting_and_products(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ROOT / "noyau", Path(tmp) / "noyau")
            target = str(Path(tmp) / "saved.json")
            for source in (WRITER, READER):
                script = "import sys; sys.path.insert(0, sys.argv[1]);\n" + source
                p = subprocess.run([sys.executable, "-I", "-S", "-c", script, tmp, target], cwd=tmp,
                                    capture_output=True, text=True, timeout=30)
                self.assertEqual(p.returncode, 0, p.stderr)

    def test_document_and_catalogue_links_resolve(self):
        for name in ("docs/C05L_AFFECTATIONS_ALTERNATIVES.md", "docs/PLAN_C05L_ET_SUITES.md"):
            path = ROOT / name
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if "://" not in link and not link.startswith("#"):
                    self.assertTrue((path.parent / link.split("#")[0]).resolve().is_file(), link)
        catalogue = json.loads((ROOT / "catalogue/c05l.json").read_text(encoding="utf-8"))
        self.assertEqual(catalogue["version"], __version__)
        self.assertEqual(catalogue["increment"], "C05l")
        for key in ("contracts", "tests", "evidence", "examples"):
            for name in catalogue[key]:
                self.assertTrue((ROOT / name).is_file(), name)
