"""Coordination checks in a disposable local repository, without a remote."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_front_paths.py"


@unittest.skipUnless(shutil.which("git"), "Local Git required for the review script")
class FrontPaths(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.git("init", "-q")
        self.base = self.commit("guide commun")

    def git(self, *args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
             "-c", "commit.gpgsign=false", *args], cwd=self.root, text=True
        ).strip()

    def commit(self, path):
        (self.root / path).write_text(path, encoding="utf-8")
        self.git("add", "--all")
        self.git("commit", "-qm", "test")
        return self.git("rev-parse", "HEAD")

    def compare(self, base, *heads):
        return subprocess.run([sys.executable, SCRIPT, base, *heads], cwd=self.root,
                              text=True, capture_output=True)

    def test_base_only_changes_do_not_belong_to_either_front(self):
        current = self.commit("main")
        self.git("checkout", "-q", "--detach", self.base)
        first = self.commit("V")
        self.git("checkout", "-q", "--detach", self.base)
        second = self.commit("D")
        result = self.compare(current, first, second)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count("(1)"), 2)

    def test_rename_flags_old_and_new_paths(self):
        self.git("mv", "guide commun", "nouveau")
        first = self.commit("V")
        self.git("checkout", "-q", "--detach", self.base)
        (self.root / "guide commun").write_text("D", encoding="utf-8")
        second = self.commit("nouveau")
        result = self.compare(self.base, first, second)
        self.assertEqual(result.returncode, 1, result.stderr)
        for path in ("guide commun", "nouveau"):
            self.assertIn(f"{path!r} {first} {second}", result.stdout)

    def test_missing_ref_is_not_a_clean_report(self):
        result = self.compare(self.base, self.base, "missing")
        self.assertEqual(result.returncode, 2)
        self.assertNotIn("Chemins communs", result.stdout)
