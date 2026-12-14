"""Build release archives from a clean, committed source tree."""

import argparse
import gzip
import hashlib
import io
import os
from pathlib import Path
import re
import subprocess
import tarfile
from datetime import datetime, timezone
import zipfile


ROOT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args])


def build(destination, wheel=False):
    if git("status", "--porcelain").strip():
        raise ValueError("Commit or save pending changes before packaging")
    version = re.search(r'__version__ = "([0-9.]+)"',
                        (ROOT / "unity_asset_doctor/__init__.py").read_text())[1]
    commit = git("rev-parse", "HEAD").decode().strip()
    epoch = int(git("show", "-s", "--format=%ct", "HEAD"))
    prefix = f"unity-asset-doctor-{version}"
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    artifacts = [destination / f"{prefix}-windows.zip", destination / f"{prefix}-linux.tar.gz"]
    wheel_path = destination / f"unity_asset_doctor-{version}-py3-none-any.whl"
    expected = [*artifacts, destination / "SHA256SUMS.txt"] + ([wheel_path] if wheel else [])
    if any(path.exists() for path in expected):
        raise ValueError("Choose a new output directory; existing release artifacts are never overwritten")
    source = git("archive", "--format=tar", "HEAD")
    with tarfile.open(fileobj=io.BytesIO(source)) as archive:
        entries = []
        for info in archive.getmembers():
            if info.isfile():
                entries.append((info.name, info.mode, archive.extractfile(info).read()))

    instructions = (f"Unity Asset Doctor {version}\nSource commit: {commit}\n\n"
                    "Requires Python 3.10 or newer. No runtime packages to install.\n"
                    "Open the dashboard address printed in the terminal.\n"
                    "Project files are read-only. Press Ctrl+C to stop.\n\n")
    windows = instructions + ("WINDOWS\nExtract this entire ZIP first. Double-click launch.cmd for a demo,\n"
                              "or drag your Unity project folder onto launch.cmd.\n"
                              "If Python is missing, install it with the PATH option enabled.\n"
                              "See README.md for Command Prompt commands.\n")
    linux = instructions + ("LINUX\nExtract the archive, open a terminal in the extracted folder, and run:\n"
                            "  bash launch.sh\n"
                            "For your project:\n"
                            "  bash launch.sh \"/path/to/UnityProject\"\n"
                            "The server binds to localhost. See README.md for remote SSH access.\n")
    stamp = datetime.fromtimestamp(epoch, timezone.utc).timetuple()[:6]
    with zipfile.ZipFile(artifacts[0], "x", compression=zipfile.ZIP_DEFLATED) as output:
        for name, mode, content in [*entries, ("START-HERE.txt", 0o644, windows.encode())]:
            if name.endswith(".cmd") or name == "START-HERE.txt":
                content = content.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
            info = zipfile.ZipInfo(f"{prefix}/{name}", stamp)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o100000 | mode) << 16
            output.writestr(info, content)
    with artifacts[1].open("xb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", filename="", mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as output:
                for name, mode, content in [*entries, ("START-HERE.txt", 0o644, linux.encode())]:
                    info = tarfile.TarInfo(f"{prefix}/{name}")
                    info.size, info.mode, info.mtime = len(content), mode, epoch
                    output.addfile(info, io.BytesIO(content))
    if wheel:
        from setuptools import build_meta
        previous = Path.cwd()
        try:
            os.chdir(ROOT)
            name = build_meta.build_wheel(str(destination))
        finally:
            os.chdir(previous)
        artifacts.append(destination / name)
    with (destination / "SHA256SUMS.txt").open("x", encoding="utf-8") as checksums:
        for path in artifacts:
            checksums.write(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
    for path in [*artifacts, destination / "SHA256SUMS.txt"]:
        print(f"{path.name}: {path.stat().st_size} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--wheel", action="store_true", help="Also build a wheel (requires setuptools and wheel)")
    args = parser.parse_args()
    try:
        build(args.output, args.wheel)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(2, str(error) + "\n")
