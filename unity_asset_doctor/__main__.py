import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .scanner import scan


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only Unity asset checks; no Unity installation required.")
    parser.add_argument("project", type=Path, nargs="?", default=Path.cwd())
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--reference-root", type=Path, action="append", default=[], help="Additional package asset directory (repeatable)")
    parser.add_argument("--fail-on", choices=["error", "warning", "never"], default="error")
    parser.add_argument("--max-texture-size", type=int, default=2048, help="Warn above this PNG source dimension (default: 2048)")
    args = parser.parse_args(argv)
    try:
        report = scan(args.project, extra_roots=args.reference_root, max_texture_size=args.max_texture_size)
    except (OSError, ValueError) as error:
        print(f"Scan failed: {error}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    else:
        for item in report.findings:
            print(f"{item.path}:{item.line}: {item.severity} [{item.rule}] {item.message}")
        print(f"Scanned {report.files} files; {len(report.findings)} findings")
    return int(args.fail_on != "never" and any(
        item.severity == "error" or args.fail_on == "warning" for item in report.findings))


if __name__ == "__main__":
    raise SystemExit(main())
