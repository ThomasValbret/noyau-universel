"""Executable guide and isolated-process distribution of C05j source modules."""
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
GUIDE = ROOT / "docs/C05J_REPRISE_MOYENS_ACTIVITES.md"


def examples():
    return re.findall(r"```python\n(.*?)```", GUIDE.read_text(encoding="utf-8"), re.S)


def run_isolated(folder, code):
    boot = "import sys\nsys.path.insert(0, " + repr(str(folder)) + ")\n"
    result = subprocess.run([sys.executable, "-I", "-S", "-c", boot + code],
                            cwd=folder, capture_output=True, text=True, timeout=30)
    if result.returncode:
        raise AssertionError(result.stdout + result.stderr)


class ExclusiveCheckpointDocumentationTests(unittest.TestCase):
    def test_three_executable_examples(self):
        blocks = examples()
        self.assertEqual(len(blocks), 3)
        for index, code in enumerate(blocks):
            with self.subTest(example=index):
                exec(compile(code, f"c05j-example-{index}", "exec"), {})

    def test_source_copy_runs_examples_without_site_packages_or_checkout(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            shutil.copytree(ROOT / "noyau", folder / "noyau", ignore=shutil.ignore_patterns("__pycache__"))
            for index, code in enumerate(examples()):
                with self.subTest(example=index):
                    run_isolated(folder, code)

    def test_new_process_loads_active_work_and_does_not_repeat_products(self):
        # The third standalone example provides a stage recipe with no Python
        # effect callback. First process saves an ACTIVE composition; the second
        # restores it and finishes, outside the checkout and without test helpers.
        prefix = examples()[2].split("saved = export_exclusive_activity_group", 1)[0]
        writer = prefix + '\nfrom noyau import codec\nfrom pathlib import Path\nPath("checkpoint.json").write_text(codec.dumps(export_exclusive_activity_group(g)), encoding="utf-8")\n'
        reader = '''from pathlib import Path
from noyau import codec
from noyau.contracts import StableId
from noyau.exclusive_activity_state import restore_exclusive_activity_group
saved = codec.loads(Path("checkpoint.json").read_text(encoding="utf-8"))
loaded = restore_exclusive_activity_group(saved)
g = loaded.group
means = StableId("demo", "means")
assert g.read(loaded.handles["task"]).mode == "running"
assert not g.means.read(means).available
assert g.state.resources.stock.bin("source").quantity == 8
assert g.state.resources.stock.bin("products").quantity == 1
assert g.state.resources.reserved("source") == 2
g = g.commit(g.prepare_advance(g.group.clock.instant(5)))
assert g.state.resources.stock.bin("source").quantity == 6
assert g.state.resources.stock.bin("products").quantity == 2
assert g.state.resources.reserved("source") == 0
assert g.means.read(means).available
assert g.read(loaded.handles["task"]).finished_at.ticks == 5
'''
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            shutil.copytree(ROOT / "noyau", folder / "noyau", ignore=shutil.ignore_patterns("__pycache__"))
            run_isolated(folder, writer)
            run_isolated(folder, reader)

    def test_runtime_does_not_import_optional_checkpoint_modules(self):
        code = "import sys; import noyau.exclusive_activities; assert 'noyau.exclusive_state' not in sys.modules; assert 'noyau.exclusive_activity_state' not in sys.modules; assert 'tkinter' not in sys.modules"
        subprocess.run([sys.executable, "-c", code], check=True, capture_output=True)

    def test_catalogue_package_and_document_references(self):
        import noyau
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        record = json.loads((ROOT / "catalogue/c05j.json").read_text(encoding="utf-8"))
        self.assertEqual(record["version"], noyau.__version__)
        self.assertEqual(project["project"]["version"], noyau.__version__)
        self.assertEqual(project["project"]["dependencies"], [])
        for name in [record["extends"], *record["contracts"], *record["tests"], *record["evidence"],
                     *(item["module"] for item in record["capabilities"].values())]:
            with self.subTest(reference=name): self.assertTrue((ROOT / name).is_file())
        for link in re.findall(r"\]\(([^)]+)\)", GUIDE.read_text(encoding="utf-8")):
            if "://" in link or link.startswith(("mailto:", "#")): continue
            target = GUIDE.parent / unquote(link.split("#", 1)[0])
            with self.subTest(link=link): self.assertTrue(target.is_file())
