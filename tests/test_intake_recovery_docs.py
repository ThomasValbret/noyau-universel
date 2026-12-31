"""Run the X1 recovery guide with the repository's isolated example checker."""
import json
from pathlib import Path
import subprocess
import sys
import unittest


class RecoveryGuideTests(unittest.TestCase):
    def test_recovery_block_is_standalone(self):
        guide = "docs/X1_REPRISE_RAPPORT.md"
        result = subprocess.run(
            [sys.executable, "-S", "scripts/check_doc_examples.py", guide],
            cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["examples"], [
            {"document": guide, "example": 1, "executed": True, "stdout": "2 running 2 8\n"}
        ])
