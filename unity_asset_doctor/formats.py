"""Bounded readers for source image dimensions and unmaterialized LFS objects."""

import re
import struct


JPEG_HEADER_LIMIT = 1024 * 1024
SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
               0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def jpeg_dimensions(data: bytes):
    """Read SOF dimensions before image data; return None if unavailable."""
    data = data[:JPEG_HEADER_LIMIT]
    if not data.startswith(b"\xff\xd8"):
        return None
    offset = 2
    while offset < len(data):
        if data[offset] != 0xFF:
            return None
        while offset < len(data) and data[offset] == 0xFF:
            offset += 1
        if offset >= len(data):
            return None
        marker = data[offset]
        offset += 1
        if marker in {0x00, 0xD8, 0xD9, 0xDA}:
            return None
        if marker == 0x01 or 0xD0 <= marker <= 0xD7:
            continue
        if offset + 2 > len(data):
            return None
        length = int.from_bytes(data[offset:offset + 2], "big")
        if length < 2 or offset + length > len(data):
            return None
        if marker in SOF_MARKERS:
            if length < 8:
                return None
            height, width = struct.unpack(">HH", data[offset + 3:offset + 7])
            components = data[offset + 7]
            if not width or not height or not components or length != 8 + 3 * components:
                return None
            return width, height
        offset += length
    return None


def is_lfs_pointer(data: bytes) -> bool:
    if len(data) > 1024:
        return False
    lines = data.splitlines()
    return bool(lines and lines[0] == b"version https://git-lfs.github.com/spec/v1"
                and any(re.fullmatch(rb"oid sha256:[0-9a-f]{64}", line) for line in lines[1:])
                and any(re.fullmatch(rb"size [0-9]+", line) for line in lines[1:]))
