import os
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parents[1]


class LauncherTests(unittest.TestCase):
    @unittest.skipIf(os.name == "nt", "POSIX launcher")
    def test_shell_launcher_help(self):
        result = subprocess.run(["bash", str(ROOT / "launch.sh"), "--help"],
                                cwd=ROOT.parent, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--demo", result.stdout)
        self.assertIn("--ui", result.stdout)

    @unittest.skipUnless(os.name == "nt", "Windows launcher")
    def test_windows_launcher_help(self):
        result = subprocess.run([os.environ.get("COMSPEC", "cmd.exe"), "/d", "/c", "launch.cmd", "--help"],
                                cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--demo", result.stdout)
        self.assertIn("--ui", result.stdout)
