"""Inspect asset metadata without launching Unity or changing project files."""

from dataclasses import asdict, dataclass
from pathlib import Path
from fnmatch import fnmatchcase
import os
import re
import struct

from .formats import JPEG_HEADER_LIMIT, is_lfs_pointer, jpeg_dimensions


GUID = re.compile(r"^guid:\s*([0-9a-fA-F]{32})\s*$", re.MULTILINE)
REFERENCE = re.compile(r"\bguid:\s*([0-9a-fA-F]{32})\b")
BUILTINS = {"0" * 32, "0000000000000000d000000000000000", "0000000000000000e000000000000000", "0000000000000000f000000000000000"}
TEXT_LIMIT = 32 * 1024 * 1024
CONFLICT = re.compile(r"^(?:<{7} .+|={7}|>{7} .+)$")


@dataclass(frozen=True, order=True)
class Finding:
    path: str
    line: int
    rule: str
    severity: str
    message: str


@dataclass
class Report:
    files: int
    findings: list[Finding]

    def to_dict(self):
        return {"schema_version": 1, "files": self.files,
                "findings": [asdict(item) for item in self.findings]}


def scan(project: Path, *, extra_roots=(), max_texture_size=2048, excludes=()) -> Report:
    if max_texture_size < 1:
        raise ValueError("Texture size threshold must be positive")
    project = project.resolve()
    if not (project / "Assets").is_dir() or (project / "Assets").is_symlink():
        raise ValueError("Expected a project containing a real Assets directory")
    findings = []
    files = []
    entries = set()
    roots = [project / "Assets"]
    if (project / "Packages").is_dir():
        roots.append(project / "Packages")
    roots.extend(Path(root).resolve() for root in extra_roots)

    def label(path):
        try:
            return path.relative_to(project).as_posix()
        except ValueError:
            return path.as_posix()

    def add(path, rule, message, severity="error", line=1):
        findings.append(Finding(label(path), line, rule, severity, message))

    def excluded(path):
        name = label(path)
        return any(fnmatchcase(name, pattern) or name == pattern.rstrip("/")
                   or name.startswith(pattern.rstrip("/") + "/") for pattern in excludes)

    for root in roots:
        if not root.is_dir() or root.is_symlink():
            raise ValueError(f"Not a real asset directory: {root}")
        def walk_error(error):
            raise OSError(f"Unable to enumerate asset directory: {error.filename}")
        for directory, dirs, names in os.walk(root, onerror=walk_error):
            base = Path(directory)
            dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not (base / d).is_symlink()
                             and not excluded(base / d))
            entries.update(base / d for d in dirs)
            for name in sorted(names):
                path = base / name
                if name.startswith(".") or path.is_symlink() or excluded(path):
                    continue
                entries.add(path)
                files.append(path)

    files = sorted(set(files))
    owners = {}
    for path in files:
        if path.suffix != ".meta":
            continue
        if not Path(str(path)[:-5]).exists():
            add(path, "orphan-meta", "Metadata has no matching file or directory")
        if path.stat().st_size > TEXT_LIMIT:
            add(path, "invalid-meta", "Metadata exceeds the 32 MiB parsing limit")
            continue
        content = path.read_text(encoding="utf-8-sig", errors="replace")
        if is_lfs_pointer(content.encode("utf-8")):
            continue
        matches = GUID.findall(content)
        if len(matches) != 1:
            add(path, "invalid-meta", "Expected exactly one top-level 32-digit GUID")
            continue
        guid = matches[0].lower()
        if guid in BUILTINS:
            add(path, "invalid-meta", "Metadata uses a reserved Unity GUID")
            continue
        owners.setdefault(guid, []).append(path)

    for guid, paths in sorted(owners.items()):
        if len(paths) > 1:
            for path in paths:
                add(path, "duplicate-guid", f"GUID {guid} is shared by: " + ", ".join(label(p) for p in paths))

    for path in sorted(entries):
        # Package manifests and lockfiles do not have Unity metadata.
        if path.suffix == ".meta" or path.name in {"manifest.json", "packages-lock.json", "package.json"}:
            continue
        if path.parent == project / "Packages" and path.is_dir() and (path / "package.json").is_file():
            continue
        if Path(str(path) + ".meta") not in entries:
            add(path, "missing-meta", "Asset or folder has no .meta file")

    for path in files:
        with path.open("rb") as stream:
            header = stream.read(1025)
        if is_lfs_pointer(header):
            add(path, "lfs-pointer", "Git LFS object has not been downloaded; materialize the asset before importing or building")
            continue
        if path.suffix.lower() in {".jpg", ".jpeg"}:
            with path.open("rb") as stream:
                dimensions = jpeg_dimensions(stream.read(JPEG_HEADER_LIMIT))
            if dimensions is None:
                add(path, "unreadable-jpeg-header", "JPEG dimensions unavailable within the 1 MiB header limit", "warning")
            elif max(dimensions) > max_texture_size:
                width, height = dimensions
                add(path, "large-texture", f"Source JPEG is {width}x{height}; threshold is {max_texture_size}px (import settings may reduce runtime size)", "warning")
        if path.suffix.lower() == ".png":
            if (len(header) < 33 or header[:8] != b"\x89PNG\r\n\x1a\n"
                    or header[8:16] != b"\x00\x00\x00\rIHDR"):
                add(path, "invalid-png-header", "PNG dimensions could not be read", "warning")
            else:
                width, height = struct.unpack(">II", header[16:24])
                if width == 0 or height == 0:
                    add(path, "invalid-png-header", "PNG has a zero dimension", "warning")
                elif max(width, height) > max_texture_size:
                    add(path, "large-texture", f"Source PNG is {width}x{height}; threshold is {max_texture_size}px (import settings may reduce runtime size)", "warning")
        is_yaml = header.lstrip(b"\xef\xbb\xbf").startswith(b"%YAML")
        is_meta = path.suffix == ".meta"
        if not is_yaml and not is_meta:
            continue
        if path.stat().st_size > TEXT_LIMIT:
            add(path, "unscanned-yaml", "YAML exceeds the 32 MiB parsing limit", "warning")
            continue
        for number, line in enumerate(path.read_text(encoding="utf-8-sig", errors="replace").splitlines(), 1):
            if CONFLICT.fullmatch(line):
                add(path, "merge-conflict", "Unresolved merge conflict marker in serialized asset", line=number)
            if is_meta and line.startswith("guid:"):
                continue
            for guid in REFERENCE.findall(line):
                guid = guid.lower()
                if guid not in owners and guid not in BUILTINS:
                    add(path, "unresolved-guid", f"GUID {guid} has no metadata in the scanned roots; it may belong to an unscanned package", "warning", number)
    return Report(len(files), sorted(set(findings)))
