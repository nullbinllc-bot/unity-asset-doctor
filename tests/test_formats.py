from pathlib import Path
import random
import struct
import tempfile
import unittest

from unity_asset_doctor.formats import JPEG_HEADER_LIMIT, is_lfs_pointer, jpeg_dimensions
from unity_asset_doctor.scanner import scan


def jpeg(width, height, marker=0xC0):
    return b"\xff\xd8\xff" + bytes([marker]) + struct.pack(">HBHHB", 11, 8, height, width, 1) + b"\x01\x11\x00\xff\xd9"


POINTER = b"version https://git-lfs.github.com/spec/v1\noid sha256:" + b"a" * 64 + b"\nsize 12345\n"


class FormatTests(unittest.TestCase):
    def test_baseline_and_progressive_dimensions(self):
        for marker in [0xC0, 0xC2]:
            self.assertEqual(jpeg_dimensions(jpeg(4096, 2048, marker)), (4096, 2048))

    def test_skip_metadata_and_fill_markers(self):
        data = jpeg(640, 480)
        data = data[:2] + b"\xff\xe1\x00\x06test\xff" + data[2:]
        self.assertEqual(jpeg_dimensions(data), (640, 480))

    def test_truncated_and_malformed_jpeg(self):
        data = jpeg(640, 480)
        for end in range(len(data) - 2):
            self.assertIsNone(jpeg_dimensions(data[:end]))
        for value in [b"", b"text", b"\xff\xd8\xff\xe1\x00\x01", jpeg(0, 10), jpeg(10, 0), b"\xff\xd8\xff\xda"]:
            self.assertIsNone(jpeg_dimensions(value))

    def test_deterministic_random_input_never_crashes(self):
        randomizer = random.Random(42)
        for length in range(256):
            data = bytes(randomizer.randrange(256) for _ in range(length))
            self.assertIsNone(jpeg_dimensions(data))
            self.assertIsInstance(is_lfs_pointer(data), bool)

    def test_header_budget(self):
        block = b"\xff\xe1\xff\xff" + b"x" * 65533
        data = b"\xff\xd8" + block * 17 + jpeg(640, 480)[2:]
        self.assertGreater(len(data), JPEG_HEADER_LIMIT)
        self.assertIsNone(jpeg_dimensions(data))

    def test_lfs_pointer_requires_fields_and_budget(self):
        self.assertTrue(is_lfs_pointer(POINTER))
        self.assertTrue(is_lfs_pointer(POINTER.replace(b"\n", b"\r\n")))
        for data in [b"", POINTER.split(b"oid")[0], POINTER.replace(b"sha256:", b"sha1:"), POINTER + b"x" * 1024]:
            self.assertFalse(is_lfs_pointer(data))

    def test_scan_jpeg_and_lfs_diagnostics(self):
        with tempfile.TemporaryDirectory(prefix="asset-doctor-formats-") as directory:
            root = Path(directory)
            assets = root / "Assets"
            assets.mkdir()
            (assets / "wide.JPG").write_bytes(jpeg(4096, 1024))
            (assets / "bad.jpeg").write_bytes(b"bad")
            (assets / "missing.png").write_bytes(POINTER)
            (assets / "script.cs.meta").write_bytes(POINTER)
            (assets / "script.cs").write_text("class Example {}")
            findings = scan(root).findings
            self.assertTrue(any(f.rule == "large-texture" for f in findings))
            self.assertTrue(any(f.rule == "unreadable-jpeg-header" for f in findings))
            self.assertEqual(len([f for f in findings if f.rule == "lfs-pointer"]), 2)
            self.assertFalse(any(f.rule in {"invalid-meta", "invalid-png-header"} for f in findings))
            self.assertFalse(any(f.rule == "large-texture" for f in scan(root, max_texture_size=4096).findings))
