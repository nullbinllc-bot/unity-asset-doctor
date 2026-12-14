import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .scanner import scan
from .reporting import apply_baseline, markdown


def main(argv=None):
    parser = argparse.ArgumentParser(description="Read-only Unity asset checks; no Unity installation required.")
    parser.add_argument("project", type=Path, nargs="?", default=Path.cwd())
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--format", choices=["text", "json", "markdown"], default="text")
    parser.add_argument("--exclude", action="append", default=[], help="Skip a path prefix or glob (repeatable; relative to project)")
    parser.add_argument("--baseline", type=Path, help="Suppress exact findings from an earlier JSON report")
    parser.add_argument("--ui", action="store_true", help="Open a local dashboard server for this project")
    parser.add_argument("--demo", action="store_true", help="Try the dashboard with a temporary sample project")
    parser.add_argument("--port", type=int, default=8765, help="Dashboard port (default: 8765)")
    parser.add_argument("--reference-root", type=Path, action="append", default=[], help="Additional package asset directory (repeatable)")
    parser.add_argument("--fail-on", choices=["error", "warning", "never"], default="error")
    parser.add_argument("--max-texture-size", type=int, default=2048, help="Warn above this PNG/JPEG source dimension (default: 2048)")
    args = parser.parse_args(argv)
    try:
        if args.ui or args.demo:
            from .server import serve
            if not 0 <= args.port <= 65535:
                raise ValueError("Port must be between 0 and 65535")
            if args.demo:
                from tempfile import TemporaryDirectory
                from .demo import create_demo
                with TemporaryDirectory(prefix="asset-doctor-demo-") as directory:
                    project = Path(directory) / "DemoProject"
                    create_demo(project)
                    serve(project, args.port)
            else:
                serve(args.project, args.port)
            return 0
        report = scan(args.project, extra_roots=args.reference_root, max_texture_size=args.max_texture_size, excludes=args.exclude)
        if args.baseline:
            report = apply_baseline(report, args.baseline)
    except (OSError, ValueError) as error:
        print(f"Scan failed: {error}", file=sys.stderr)
        return 2
    if args.format == "json":
        print(json.dumps(report.to_dict(), indent=2))
    elif args.format == "markdown":
        print(markdown(report), end="")
    else:
        for item in report.findings:
            print(f"{item.path}:{item.line}: {item.severity} [{item.rule}] {item.message}")
        print(f"Scanned {report.files} files; {len(report.findings)} findings")
    return int(args.fail_on != "never" and any(
        item.severity == "error" or args.fail_on == "warning" for item in report.findings))


if __name__ == "__main__":
    raise SystemExit(main())
