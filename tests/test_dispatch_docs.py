"""Executable guide, catalogue and bounded cost probe for optional C05k."""
import json
from pathlib import Path
import re
import unittest

from noyau import __version__
from benchmarks.c05k_dispatch import run

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/C05K_AFFECTATION_ET_ATTENTE.md"


class DispatchDocumentationTests(unittest.TestCase):
    def test_self_contained_python_guide_example(self):
        blocks = re.findall(r"```python\n(.*?)\n```", GUIDE.read_text(encoding="utf-8"), re.S)
        self.assertEqual(len(blocks), 1)
        for block in blocks:
            exec(compile(block, str(GUIDE), "exec"), {"__name__": "__guide__"})

    def test_document_and_catalogue_links_resolve(self):
        for name in ("docs/C05K_AFFECTATION_ET_ATTENTE.md", "docs/PLAN_C05K_ET_SUITES.md"):
            path = ROOT / name
            for link in re.findall(r"\]\(([^)]+)\)", path.read_text(encoding="utf-8")):
                if "://" not in link and not link.startswith("#"):
                    self.assertTrue((path.parent / link.split("#")[0]).resolve().is_file(), link)
        catalogue = json.loads((ROOT / "catalogue/c05k.json").read_text(encoding="utf-8"))
        self.assertEqual(catalogue["version"], __version__)
        self.assertEqual(catalogue["increment"], "C05k")
        for key in ("contracts", "tests", "evidence", "examples"):
            for path in catalogue[key]:
                self.assertTrue((ROOT / path).is_file(), path)

    def test_bounded_probe_measures_three_different_winner_patterns(self):
        result = run([8], repeats=1)
        self.assertEqual([x["started"] for x in result["cases"]], [0, 1, 8])
        self.assertFalse(result["target_hardware_qualification"])
        for case in result["cases"]:
            for operation in ("inspect", "prepare", "restore"):
                self.assertGreaterEqual(case[operation]["median_ns"], 0)
                self.assertGreaterEqual(case[operation]["peak_bytes"], 0)

    def test_ci_probe_records_environment_without_timing_acceptance_threshold(self):
        result = run([32, 128], repeats=3)
        self.assertEqual(len(result["cases"]), 6)
        # Captured in the CI log as evidence of this execution, not a threshold
        # that could turn a noisy runner into a correctness failure.
        print("C05K_BENCHMARK_JSON=" + json.dumps(result, sort_keys=True))
