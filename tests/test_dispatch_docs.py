"""Executable guide, catalogue and untimed probe contracts for C05k.

Published measurements are pinned evidence, not something CI must remeasure.
The benchmark CLI remains explicit. Tests exercise its semantics with a stub
measurement boundary, and never invoke its timers or allocation tracer.
"""
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch

from noyau import __version__
from benchmarks.c05k_dispatch import run

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "docs/C05K_AFFECTATION_ET_ATTENTE.md"


def unmeasured(operation, repeats):
    """One contract execution, deliberately no timing or memory measurement."""
    return {"median_ns": 0, "peak_bytes": 0}, operation()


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

    def test_bounded_probe_contracts_without_new_measurement(self):
        with patch("benchmarks.c05k_dispatch.measured", side_effect=unmeasured) as measured, \
             patch("benchmarks.c05k_dispatch.time.perf_counter_ns", side_effect=AssertionError("timer")), \
             patch("benchmarks.c05k_dispatch.tracemalloc.start", side_effect=AssertionError("tracer")):
            result = run([8], repeats=1)
        self.assertEqual(measured.call_count, 9)
        self.assertEqual([x["started"] for x in result["cases"]], [0, 1, 8])
        self.assertFalse(result["target_hardware_qualification"])
        # Stub zeroes are testing sentinels, never published as measurements.
        for case in result["cases"]:
            for operation in ("inspect", "prepare", "restore"):
                self.assertEqual(case[operation], {"median_ns": 0, "peak_bytes": 0})

    def test_probe_rejects_bad_inputs_before_measurement(self):
        with patch("benchmarks.c05k_dispatch.measured", side_effect=AssertionError("measurement")), \
             patch("benchmarks.c05k_dispatch.fixture", side_effect=AssertionError("fixture")):
            for sizes, repeats in (([], 1), ([0], 1), ([1025], 1), ([True], 1),
                                   ([8], 0), ([8], 11), ([8], True)):
                with self.subTest(sizes=sizes, repeats=repeats), self.assertRaises(ValueError):
                    run(sizes, repeats)
