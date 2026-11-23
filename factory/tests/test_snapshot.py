from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from factory.run import Run, Stop, git


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.checkout = Path(temp.name)
        git(self.checkout, "init", "-b", "factory/test")
        git(self.checkout, "config", "user.name", "Factory Test")
        git(self.checkout, "config", "user.email", "test@example.invalid")
        (self.checkout / "tests").mkdir()
        (self.checkout / "tests" / "baseline.py").write_text("baseline\n")
        (self.checkout / ".gitignore").write_text("*.cache\n")
        git(self.checkout, "add", "-A")
        git(self.checkout, "commit", "-m", "Baseline")
        self.baseline = git(self.checkout, "rev-parse", "HEAD")
        self.runner = Run(self.checkout, self.checkout, "Test", {
            "writable": ["tests/"], "protected_existing": ["tests/"],
        })

    def snapshot(self):
        return self.runner.snapshot(self.baseline, self.baseline, "factory/test")

    def test_preserves_new_tests_and_removes_ignored_files(self):
        (self.checkout / "tests" / "regression.py").write_text("new test\n")
        ignored = self.checkout / "tests" / "generated.cache"
        ignored.write_text("temporary\n")
        candidate = self.snapshot()
        self.assertEqual(git(self.checkout, "show", f"{candidate}:tests/regression.py"), "new test")
        self.assertFalse(ignored.exists())

    def test_rejects_changes_to_protected_baseline_tests(self):
        (self.checkout / "tests" / "baseline.py").write_text("weakened\n")
        with self.assertRaisesRegex(Stop, "Existing protected file changed"):
            self.snapshot()

    def test_rejects_changes_outside_the_writable_paths(self):
        (self.checkout / ".gitignore").write_text("different\n")
        with self.assertRaisesRegex(Stop, "Out-of-scope path"):
            self.snapshot()
