import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from unity_asset_doctor.__main__ import main
from unity_asset_doctor.reporting import apply_baseline, markdown
from unity_asset_doctor.scanner import Finding, Report, scan


class WorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="asset-doctor-workflow-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "Assets").mkdir()

    def test_importer_references(self):
        (self.root / "Assets/a.png").write_bytes(b"bad image")
        (self.root / "Assets/a.png.meta").write_text("guid: " + "a" * 32 + "\nImporter:\n  ref: {guid: " + "b" * 32 + "}\n")
        refs = [f for f in scan(self.root).findings if f.rule == "unresolved-guid"]
        self.assertEqual(len(refs), 1)
        self.assertEqual(refs[0].line, 3)

    def test_merge_conflicts(self):
        (self.root / "Assets/a.asset").write_text("%YAML 1.1\n<<<<<<< HEAD\nx: 1\n=======\nx: 2\n>>>>>>> branch\n")
        conflicts = [f for f in scan(self.root).findings if f.rule == "merge-conflict"]
        self.assertEqual([f.line for f in conflicts], [2, 4, 6])

    def test_byte_order_mark_yaml(self):
        (self.root / "Assets/a.asset").write_text("\ufeff%YAML 1.1\nref: {guid: " + "b" * 32 + "}", encoding="utf-8")
        self.assertIn("unresolved-guid", {f.rule for f in scan(self.root).findings})

    def test_excluded_subtree(self):
        (self.root / "Assets/Vendor").mkdir()
        (self.root / "Assets/Vendor/file.txt").write_text("vendor")
        self.assertTrue(scan(self.root).findings)
        self.assertEqual(scan(self.root, excludes=["Assets/Vendor"]).findings, [])

    def test_exclusion_glob(self):
        (self.root / "Assets/note.txt").write_text("note")
        self.assertEqual(scan(self.root, excludes=["Assets/*.txt"]).files, 0)

    def test_baseline_only_hides_exact_findings(self):
        (self.root / "Assets/old.txt").write_text("old")
        original = scan(self.root)
        baseline = self.root / "baseline.json"
        baseline.write_text(json.dumps(original.to_dict()))
        (self.root / "Assets/new.txt").write_text("new")
        result = apply_baseline(scan(self.root), baseline)
        self.assertEqual([f.path for f in result.findings], ["Assets/new.txt"])
        self.assertEqual(result.files, 2)

    def test_invalid_baselines(self):
        baseline = self.root / "baseline.json"
        for data in [[], {}, {"schema_version": 1, "findings": [None]},
                     {"schema_version": 1, "findings": [{"path": "x"}]}]:
            baseline.write_text(json.dumps(data))
            with self.subTest(data=data), self.assertRaises(ValueError):
                apply_baseline(Report(0, []), baseline)

    def test_cli_baseline_and_markdown(self):
        (self.root / "Assets/a.txt").write_text("x")
        baseline = self.root / "baseline.json"
        baseline.write_text(json.dumps(scan(self.root).to_dict()))
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([str(self.root), "--baseline", str(baseline), "--format", "markdown"]), 0)
        self.assertIn("0 errors, 0 warnings", output.getvalue())
        baseline.write_text("broken json")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(self.root), "--baseline", str(baseline)]), 2)

    def test_markdown_escapes_untrusted_names(self):
        text = markdown(Report(1, [Finding("Assets/<script>|x\ny", 1, "test", "error", "<img>`")]))
        self.assertNotIn("<script>", text)
        self.assertIn("&#124;", text)
        self.assertIn("&lt;img&gt;&#96;", text)
