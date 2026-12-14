"""Portable reports and explicit suppression of previously reviewed findings."""

from collections import Counter
import json
from pathlib import Path

from .scanner import Report


def apply_baseline(report: Report, baseline: Path) -> Report:
    data = json.loads(baseline.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("findings"), list):
        raise ValueError("Baseline must be a schema_version 1 JSON report")
    keys = []
    for item in data["findings"]:
        if (not isinstance(item, dict) or any(not isinstance(item.get(key), str)
                for key in ("path", "rule", "severity", "message"))
                or type(item.get("line")) is not int or item["line"] < 1):
            raise ValueError("Baseline contains an invalid finding")
        keys.append(tuple(item[key] for key in ("path", "line", "rule", "severity", "message")))
    known = set(keys)
    return Report(report.files, [item for item in report.findings
                  if (item.path, item.line, item.rule, item.severity, item.message) not in known])


def markdown(report: Report) -> str:
    def cell(value):
        return str(value).replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("|", "&#124;").replace("\r", " ").replace("\n", " ").replace("`", "&#96;")
    counts = Counter(item.severity for item in report.findings)
    rows = ["# Unity Asset Doctor report", "",
            f"Scanned {report.files} files. {counts['error']} errors, {counts['warning']} warnings.", "",
            "| Path | Line | Severity | Rule | Message |", "| --- | ---: | --- | --- | --- |"]
    rows.extend("| " + " | ".join(cell(value) for value in
                (item.path, item.line, item.severity, item.rule, item.message)) + " |"
                for item in report.findings)
    return "\n".join(rows) + "\n"
