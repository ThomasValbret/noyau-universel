"""Execute every Python example in the C05e guide, independently."""
from pathlib import Path
import re
import unittest

class ActivityDocumentationTests(unittest.TestCase):
    def test_examples_are_executable(self):
        path = Path(__file__).resolve().parents[1] / "docs" / "C05E_ACTIVITES_DANS_LE_TEMPS.md"
        examples = re.findall(r"```python\n(.*?)\n```", path.read_text(encoding="utf-8"), re.S)
        self.assertEqual(len(examples), 3)
        for index, code in enumerate(examples):
            with self.subTest(example=index):
                exec(compile(code, str(path) + ":" + str(index), "exec"), {})
