"""Merge every build/**/coverage.dat into reports/coverage.json and annotated source."""

import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
POINT = re.compile(r"C '(.*)' (\d+)")
GATED = ("line", "branch")


def parse(text):
    """Map each coverage point to its hit count, adding up instances of the same module."""
    hits = defaultdict(int)
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        match = POINT.fullmatch(line)
        if not match:
            raise ValueError(f"unrecognized coverage line: {line!r}")
        fields = dict(f.split("\x02", 1) for f in match[1].split("\x01") if f)
        fields["f"] = fields["f"].removeprefix(f"{ROOT}/").removeprefix(f"{ROOT}\\").replace("\\", "/")
        hits[tuple(sorted((k, v) for k, v in fields.items() if k != "h"))] += int(match[2])
    if not hits:
        raise ValueError("no coverage points found")
    return [(dict(key), count) for key, count in hits.items()]


def kind_of(fields):
    return fields["page"].split("/")[0].removeprefix("v_")


def percentages(points):
    summary = {}
    for kind in sorted({kind_of(f) for f, _ in points}):
        counts = [n for f, n in points if kind_of(f) == kind]
        hit = sum(n > 0 for n in counts)
        summary[kind] = {"hit": hit, "total": len(counts), "percent": round(100 * hit / len(counts), 2)}
    return summary


def summarize(text):
    points = parse(text)
    missed = {"gated": [], "not_gated": []}
    for f, n in sorted(points, key=lambda p: (p[0]["f"], int(p[0]["l"]), p[0]["o"])):
        if n == 0:
            group = "gated" if kind_of(f) in GATED else "not_gated"
            missed[group].append(f"{f['f']}:{f['l']} {kind_of(f)} {f['o']}")
    return {
        "total": percentages(points),
        "files": {
            name: percentages([p for p in points if p[0]["f"] == name]) for name in sorted({f["f"] for f, _ in points})
        },
        "missed": missed,
    }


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
    for name, kinds in {**summary["files"], "TOTAL": summary["total"]}.items():
        print(Path(name).name, *(f"{kind} {c['hit']}/{c['total']}" for kind, c in kinds.items()), sep="  ")
    for group, points in summary["missed"].items():
        print(f"missed, {group.replace('_', ' ')}: {len(points)}", *points, sep="\n  ")


if __name__ == "__main__":
    main()
