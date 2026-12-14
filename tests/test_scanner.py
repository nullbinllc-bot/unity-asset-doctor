import contextlib
import hashlib
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from unity_asset_doctor.scanner import scan
from unity_asset_doctor.__main__ import main


A = "a" * 32
B = "b" * 32


class ScannerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="asset-doctor-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "Assets").mkdir()

    def write(self, name, content="", guid=None):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, bytes):
            path.write_bytes(content)
        else:
            path.write_text(content, encoding="utf-8")
        if guid:
            Path(str(path) + ".meta").write_text(f"fileFormatVersion: 2\nguid: {guid}\n")
        return path

    def rules(self, **kwargs):
        return {f.rule for f in scan(self.root, **kwargs).findings}

    def test_valid_project(self):
        self.write("Assets/thing.asset", "%YAML 1.1\nref: {fileID: 1, guid: " + A + "}", A)
        self.assertEqual(scan(self.root).findings, [])

    def test_missing_meta(self):
        self.write("Assets/a.txt")
        self.assertIn("missing-meta", self.rules())

    def test_folder_metadata(self):
        (self.root / "Assets/Folder").mkdir()
        self.assertIn("missing-meta", self.rules())
        self.write("Assets/Folder.meta", "guid: " + A)
        self.assertEqual(scan(self.root).findings, [])

    def test_orphan_metadata(self):
        self.write("Assets/gone.meta", "guid: " + A)
        self.assertIn("orphan-meta", self.rules())

    def test_invalid_guid(self):
        self.write("Assets/a.txt", "")
        for content in ["guid: xyz", "guid: " + A + "\nguid: " + B, "guid: " + "0" * 32]:
            with self.subTest(content=content):
                self.write("Assets/a.txt.meta", content)
                self.assertIn("invalid-meta", self.rules())

    def test_duplicate_guid_is_case_insensitive(self):
        self.write("Assets/a.txt", guid=A)
        self.write("Assets/b.txt", guid=A.upper())
        duplicates = [f for f in scan(self.root).findings if f.rule == "duplicate-guid"]
        self.assertEqual(len(duplicates), 2)

    def test_reference_reports_line(self):
        self.write("Assets/a.prefab", "%YAML 1.1\nref: {guid: " + B + "}", A)
        finding = scan(self.root).findings[0]
        self.assertEqual((finding.rule, finding.line, finding.severity), ("unresolved-guid", 2, "warning"))

    def test_builtin_references(self):
        self.write("Assets/a.asset", "%YAML 1.1\nref: {guid: 0000000000000000f000000000000000}", A)
        self.assertEqual(scan(self.root).findings, [])

    def test_non_yaml_not_searched(self):
        self.write("Assets/a.cs", "guid: " + B, A)
        self.assertEqual(scan(self.root).findings, [])

    def test_extra_package_root_resolves_reference(self):
        self.write("Assets/a.prefab", "%YAML 1.1\nref: {guid: " + B + "}", A)
        self.write("PackageCache/pkg/thing.txt", guid=B)
        self.assertEqual(scan(self.root, extra_roots=[self.root / "PackageCache/pkg"]).findings, [])

    def test_manifests_do_not_need_meta(self):
        self.write("Packages/manifest.json", "{}")
        self.write("Packages/packages-lock.json", "{}")
        self.assertEqual(scan(self.root).findings, [])

    def test_embedded_package_root_does_not_need_meta(self):
        self.write("Packages/com.example.tools/package.json", "{}")
        self.write("Packages/com.example.tools/tool.cs", "", A)
        self.assertEqual(scan(self.root).findings, [])

    def test_hidden_and_symlinked_files_skipped(self):
        self.write("Assets/.hidden")
        self.write("Outside/secret")
        try:
            (self.root / "Assets/link").symlink_to(self.root / "Outside", target_is_directory=True)
            (self.root / "Assets/filelink").symlink_to(self.root / "Outside/secret")
        except OSError:
            self.skipTest("Symlink creation is unavailable for this user")
        self.assertEqual(scan(self.root).files, 0)

    def test_read_only_and_deterministic(self):
        self.write("Assets/a.txt", "keep this", A)
        def snapshot():
            return {p.relative_to(self.root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                    for p in self.root.rglob("*") if p.is_file()}
        before = snapshot()
        self.assertEqual(scan(self.root).to_dict(), scan(self.root).to_dict())
        self.assertEqual(before, snapshot())

    def test_png_size_and_invalid_header(self):
        def chunk(name, data):
            return struct.pack(">I", len(data)) + name + data + struct.pack(">I", zlib.crc32(name + data))
        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 4096, 1, 8, 0, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(b"\0" * 4097)) + chunk(b"IEND", b"")
        self.write("Assets/wide.png", png, A)
        self.assertIn("large-texture", self.rules())
        self.assertNotIn("large-texture", self.rules(max_texture_size=4096))
        self.write("Assets/bad.png", b"broken", B)
        self.assertIn("invalid-png-header", self.rules())

    def test_invalid_project_and_threshold(self):
        with self.assertRaises(ValueError):
            scan(self.root / "absent")
        with self.assertRaises(ValueError):
            scan(self.root, max_texture_size=0)

    def test_cli_json_and_exit_policy(self):
        self.write("Assets/a.prefab", "%YAML 1.1\nref: {guid: " + B + "}", A)
        for policy, expected in [("error", 0), ("warning", 1), ("never", 0)]:
            with contextlib.redirect_stdout(io.StringIO()) as output:
                code = main([str(self.root), "--format", "json", "--fail-on", policy])
            self.assertEqual(code, expected)
            self.assertEqual(json.loads(output.getvalue())["schema_version"], 1)
        self.write("Assets/no-meta.txt")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main([str(self.root)]), 1)
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(self.root / "absent")]), 2)


if __name__ == "__main__":
    unittest.main()
