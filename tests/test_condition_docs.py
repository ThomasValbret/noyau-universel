"""Executable abstract documentation and isolated distribution contracts."""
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
GUIDE = ROOT / "docs/C05M_CONDITIONS_DATEES.md"

WRITER = '''
import json
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_dispatch import ActivityDispatch, DispatchPolicy
from noyau.assignment_dispatch import AssignmentQueue
from noyau.condition_dispatch import ConditionedAssignments
from noyau.condition_dispatch_state import export_conditioned
from noyau.conditions import ConditionEvidence, EvidenceSource
from noyau.contracts import Origin, StableId
from noyau.exclusive import ExclusiveBook, ReusableMeans
from noyau.exclusive_activities import ExclusiveActivityGroup
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import Recipe, ResourcePort
sid = lambda s: StableId("dist", s)
clock = Clock(sid("clock"), sid("epoch"))
stock = StockBook([ResourceKind("raw", "u"), ResourceKind("piece", "u")],
                  [StockBin("raw", "raw", 8, 8), StockBin("piece", "piece", 0, 8)])
group = ExclusiveActivityGroup(ActivityGroup(clock, ResourceState(ReservationBook(stock), None)),
                               ExclusiveBook([ReusableMeans(sid("tool"))]))
recipe = Recipe("convert", 1, [ResourcePort("in", "raw", 2)], [ResourcePort("out", "piece", 1)])
action = StageAction(recipe, {"in": "raw", "out": "piece"}, funding="reserved")
handles = []
for name, durations in (("A", (2, 4)), ("B", (2,))):
    definition = ActivityDefinition(name, clock, [Stage(str(i), clock.duration(n)) for i, n in enumerate(durations)])
    added = group.prepare_add(name, definition, {s.id: action for s in definition.stages},
                              means=[sid("tool")], claims=[Claim("raw", 2*len(durations))])
    assert added.accepted
    group = group.commit(added); handles.append(added.handle)
owner = ConditionedAssignments(AssignmentQueue(ActivityDispatch(group, DispatchPolicy("fifo", "bypass"))))
for h in handles:
    owner = owner.commit(owner.prepare_enqueue(h, gates=["admit"]))
source = EvidenceSource("declaration", Origin("input", sid("source"), sid("old")),
                        sid("old"), sid("subject"), sid("context"), clock.instant(0), clock.instant(0))
owner = owner.commit(owner.prepare_record(ConditionEvidence("admit", True, source, clock.instant(0), clock.instant(5))))
owner = owner.commit(owner.prepare_dispatch())
owner = owner.commit(owner.prepare_advance(clock.instant(2)))
assert owner.group.state.resources.stock.bin("piece").quantity == 1
assert owner.group.state.resources.stock.bin("raw").quantity == 6
with open(sys.argv[2], "w", encoding="utf-8") as target:
    json.dump(export_conditioned(owner), target)
'''

READER = '''
import json
from noyau.condition_dispatch_state import restore_conditioned
from noyau.conditions import ConditionEvidence, EvidenceSource
from noyau.contracts import Origin, StableId
with open(sys.argv[2], encoding="utf-8") as source:
    loaded = restore_conditioned(json.load(source))
owner = loaded.owner
clock = owner.conditions.clock
sid = lambda s: StableId("dist", s)
assert owner.group.state.resources.stock.bin("piece").quantity == 1
assert owner.group.state.resources.stock.bin("raw").quantity == 6
assert owner.group.means.read(sid("tool")).ticket.holder == "A"
owner = owner.commit(owner.prepare_advance(clock.instant(6)))
waiting = owner.prepare_dispatch()
assert waiting.decisions[0].outcome == "waiting"
assert waiting.conditions[0].status == "expired"
assert owner.group.state.resources.stock.bin("piece").quantity == 2
assert owner.group.state.resources.stock.bin("raw").quantity == 4
fresh = EvidenceSource("observation", Origin("input", sid("source"), sid("new")),
                       sid("new"), sid("subject"), sid("context"), clock.instant(6), clock.instant(6))
renew = owner.prepare_record(ConditionEvidence("admit", True, fresh, clock.instant(6), clock.instant(10)),
                             expected=loaded.condition_tickets["admit"])
assert renew.accepted
owner = owner.commit(renew)
owner = owner.commit(owner.prepare_dispatch())
assert owner.group.read(loaded.handles["B"]).started_at.ticks == 6
owner = owner.commit(owner.prepare_advance(clock.instant(8)))
assert owner.group.state.resources.stock.bin("piece").quantity == 3
assert owner.group.state.resources.stock.bin("raw").quantity == 2
assert owner.group.means.leases == {}
assert owner.queue.dispatch.entries == {}
'''


class ConditionDocumentationTests(unittest.TestCase):
    def examples(self):
        blocks = re.findall(r"```python\n(.*?)\n```", GUIDE.read_text(encoding="utf-8"), re.S)
        self.assertEqual(len(blocks), 2)
        return blocks

    def test_examples_are_standalone(self):
        for block in self.examples():
            exec(compile(block, str(GUIDE), "exec"), {"__name__": "__guide__"})

    def test_isolated_examples_without_site_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ROOT / "noyau", Path(tmp) / "noyau")
            for block in self.examples():
                script = "import sys; sys.path.insert(0, sys.argv[1]);\n" + block
                p = subprocess.run([sys.executable, "-I", "-S", "-c", script, tmp], cwd=tmp,
                                    capture_output=True, text=True, timeout=30)
                self.assertEqual(p.returncode, 0, p.stderr)

    def test_new_interpreter_preserves_materials_and_requires_fresh_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            shutil.copytree(ROOT / "noyau", Path(tmp) / "noyau")
            target = str(Path(tmp) / "saved.json")
            for block in (WRITER, READER):
                script = "import sys; sys.path.insert(0, sys.argv[1]);\n" + block
                p = subprocess.run([sys.executable, "-I", "-S", "-c", script, tmp, target], cwd=tmp,
                                    capture_output=True, text=True, timeout=30)
                self.assertEqual(p.returncode, 0, p.stderr)

    def test_runtime_keeps_notice_bridge_and_checkpoint_optional(self):
        script = "import sys; import noyau.condition_dispatch; assert not any(n in sys.modules for n in ('noyau.condition_state', 'noyau.condition_dispatch_state', 'noyau.condition_notices', 'noyau.information_delivery', 'tkinter'))"
        p = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)

    def test_catalogue_and_guide_references_resolve(self):
        for name in ("docs/C05M_CONDITIONS_DATEES.md", "docs/PLAN_C05M_ET_SUITES.md"):
            path = ROOT / name
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if "://" not in link and not link.startswith("#"):
                    self.assertTrue((path.parent / link.split("#")[0]).resolve().is_file(), link)
        catalogue = json.loads((ROOT / "catalogue/c05m.json").read_text(encoding="utf-8"))
        self.assertEqual(catalogue["version"], __version__)
        self.assertEqual(catalogue["increment"], "C05m")
        for key in ("contracts", "tests", "evidence", "examples"):
            for name in catalogue[key]:
                self.assertTrue((ROOT / name).is_file(), name)
