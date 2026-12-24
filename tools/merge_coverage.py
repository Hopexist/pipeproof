"""Merge every build/**/coverage.dat into reports/coverage.json and annotated source."""

import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POINT = re.compile(r"C '(.*)' (\d+)")


def summarize(text):
    """Count hit and total points per kind in Verilator's coverage.dat text."""
    hits = defaultdict(int)
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        match = POINT.fullmatch(line)
        if not match:
            raise ValueError(f"unrecognized coverage line: {line!r}")
        fields = dict(f.split("\x02", 1) for f in match[1].split("\x01") if f)
        kind = fields["page"].split("/")[0].removeprefix("v_")
        # Drop the hierarchy so instances of one module share a point.
        key = (kind, *sorted((k, v) for k, v in fields.items() if k != "h"))
        hits[key] += int(match[2])
    if not hits:
        raise ValueError("no coverage points found")

    summary = {}
    for kind in sorted({key[0] for key in hits}):
        counts = [n for key, n in hits.items() if key[0] == kind]
        hit = sum(n > 0 for n in counts)
        summary[kind] = {"hit": hit, "total": len(counts), "percent": round(100 * hit / len(counts), 2)}
    return summary


def main():
    data = sorted(str(p) for p in (ROOT / "build").rglob("coverage.dat"))
    if not data:
        sys.exit("No coverage.dat under build/. Run 'make test' first.")
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    merged = reports / "merged.dat"
    subprocess.run(["verilator_coverage", "--write", str(merged), *data], check=True)
    subprocess.run(
        ["verilator_coverage", "--annotate-all", "--annotate", str(reports / "annotated"), str(merged)],
        check=True,
        cwd=ROOT,
    )
    summary = summarize(merged.read_text())
    (reports / "coverage.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
