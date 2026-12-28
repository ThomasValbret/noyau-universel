"""C05g guide examples and real restart in separate isolated interpreters.

This copies package sources, not a built wheel. Temporary file I/O demonstrates
an application handoff, not resilience to a crash during a disk write.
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
GUIDE = ROOT / "docs/C05G_REPRISE_RESSOURCES_ACTIVITES.md"


class GroupCheckpointDocumentationTests(unittest.TestCase):
    def test_three_standalone_examples(self):
        examples = re.findall(r"^```python\s*\n(.*?)^```\s*$", GUIDE.read_text(encoding="utf-8"), re.M | re.S)
        self.assertEqual(len(examples), 3)
        for number, code in enumerate(examples, 1):
            with self.subTest(example=number):
                result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True,
                                        text=True, timeout=30)
                self.assertEqual(result.returncode, 0, result.stderr)

    def test_documents_and_catalogue_resolve(self):
        paths = [ROOT / p for p in ("README.md", "docs/C05G_REPRISE_RESSOURCES_ACTIVITES.md",
                                    "docs/PLAN_C05E_ET_SUITES.md", "docs/families/F15-persistance.md")]
        for path in paths:
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if "://" in link or link.startswith(("mailto:", "#")):
                    continue
                target = path.parent / unquote(link.split("#", 1)[0])
                with self.subTest(path=path.name, link=link):
                    self.assertTrue(target.exists(), str(target))
        delta = json.loads((ROOT / "catalogue/c05g.json").read_text(encoding="utf-8"))
        for name in [delta["extends"], *delta["contracts"], *delta["tests"], *delta["evidence"],
                     *(cap["module"] for cap in delta["capabilities"].values())]:
            self.assertTrue((ROOT / name).exists(), name)
        self.assertEqual(delta["version"], __import__("noyau").__version__)

    def test_runtime_import_does_not_load_optional_checkpoint_adapters(self):
        script = """
import sys
import noyau.activity_group
assert 'noyau.activity_group_state' not in sys.modules
assert 'noyau.resource_checkpoint' not in sys.modules
import noyau.activity_group_state
assert not any(name in sys.modules for name in (
    'tkinter', 'noyau.graphics', 'noyau.occupancy', 'noyau.networks', 'pickle'))
"""
        run = subprocess.run([sys.executable, "-c", script], cwd=ROOT, capture_output=True,
                             text=True, timeout=30)
        self.assertEqual(run.returncode, 0, run.stderr)

    def test_new_interpreter_resumes_source_copy_without_replaying_start(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp); library = base / "lib"; library.mkdir()
            shutil.copytree(ROOT / "noyau", library / "noyau",
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            work = base / "work"; work.mkdir()
            prefix = "import sys; sys.path.insert(0, " + repr(str(library)) + ")\n"
            common = """
from pathlib import Path
from noyau import codec
from noyau.activities import ActivityDefinition, Stage
from noyau.activity_group import ActivityGroup
from noyau.activity_group_state import export_activity_group, restore_activity_group
from noyau.commands import Accept
from noyau.contracts import StableId
from noyau.reservations import Claim, ReservationBook
from noyau.resource_actions import EffectRule, ResourceState
from noyau.resource_activities import StageAction
from noyau.stocks import ResourceKind, StockBin, StockBook
from noyau.temporal import Clock
from noyau.transformations import Recipe, ResourcePort
calls = []
def record(data, payload, plan):
    calls.append(payload['stage'])
    return Accept({'n': data['n'] + 1}, None)
rule = EffectRule('record', 1, record)
c = Clock(StableId('isolated', 'time'), StableId('isolated', 'epoch'))
"""
            first = prefix + common + """
stock = StockBook([ResourceKind('raw', 'u'), ResourceKind('piece', 'u')], [
    StockBin('source', 'raw', 6, 6), StockBin('out', 'piece', 0, 3)])
group = ActivityGroup(c, ResourceState(ReservationBook(stock), {'n': 0}))
definition = ActivityDefinition('work', c, [Stage('first', c.duration(0)), Stage('last', c.duration(3))])
recipe = Recipe('make', 1, [ResourcePort('in', 'raw', 2)], [ResourcePort('out', 'piece', 1)])
action = StageAction(recipe, {'in': 'source', 'out': 'out'}, funding='reserved', rule=rule)
p = group.prepare_add('job', definition, {'first': action, 'last': action}, claims=[Claim('source', 4)])
group = group.commit(p); handle = p.handle
group = group.commit(group.prepare_start(handle))
group = group.commit(group.prepare_advance(c.instant(1)))
group = group.commit(group.prepare_pause(handle))
Path('checkpoint.json').write_text(codec.dumps(export_activity_group(group)), encoding='utf-8')
assert calls == ['first']
assert group.state.data == {'n': 1}
print('isolated-export: OK')
"""
            second = prefix + common + """
loaded = restore_activity_group(codec.loads(Path('checkpoint.json').read_text(encoding='utf-8')), rules=[rule])
group, handle = loaded.group, loaded.handles['job']
assert calls == []
assert group.state.data == {'n': 1}
assert group.state.resources.reserved('source') == 2
group = group.commit(group.prepare_advance(c.instant(10)))
group = group.commit(group.prepare_resume(handle))
group = group.commit(group.prepare_advance(c.instant(100)))
assert calls == ['last']
assert group.state.data == {'n': 2}
assert group.state.resources.stock.bin('source').quantity == 2
assert group.state.resources.stock.bin('out').quantity == 2
assert group.read(handle).finished_at.ticks == 12
assert not any('site-packages' in p for p in sys.path)
assert not any(n in sys.modules for n in ('tkinter', 'noyau.graphics', 'noyau.occupancy', 'noyau.networks'))
print('isolated-restart: OK')
"""
            for script, expected in ((first, "isolated-export: OK"), (second, "isolated-restart: OK")):
                run = subprocess.run([sys.executable, "-I", "-S", "-c", script], cwd=work,
                                     capture_output=True, text=True, timeout=30)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertIn(expected, run.stdout)


if __name__ == "__main__":
    unittest.main()
