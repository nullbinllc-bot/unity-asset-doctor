from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from unity_asset_doctor.__main__ import main
from unity_asset_doctor.demo import create_demo
from unity_asset_doctor.scanner import scan


class DemoTests(unittest.TestCase):
    def test_synthetic_demo_and_refusal_to_overwrite(self):
        with tempfile.TemporaryDirectory(prefix="asset-doctor-demo-test-") as directory:
            project = Path(directory) / "Example"
            create_demo(project)
            rules = {f.rule for f in scan(project).findings}
            self.assertTrue({"duplicate-guid", "missing-meta", "unresolved-guid", "merge-conflict", "large-texture"} <= rules)
            with self.assertRaises(ValueError):
                create_demo(project)

    def test_one_command_demo_launch_and_cleanup(self):
        captured = []

        def serve(project, port):
            self.assertTrue((project / "Assets").is_dir())
            self.assertEqual(port, 9876)
            captured.append(project)

        with patch("unity_asset_doctor.server.serve", side_effect=serve):
            self.assertEqual(main(["--demo", "--port", "9876"]), 0)
        self.assertFalse(captured[0].exists())
