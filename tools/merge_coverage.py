"""Merge all coverage under build/ into reports/coverage.json and annotated source, then apply the gates.

The gates are 100% of lines, branches and functional bins. Nothing is waived, so there is no waiver file.
"""

import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import report
from lib.coverage import ALL_BINS, REQUIRED, reason_excluded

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


def functional(runs):
    """runs: (testbench, seed, the directed program's name or None, bin hits) for each program that ran."""
    hits, random_hits, examples, seeds = defaultdict(int), defaultdict(int), {}, set()
    for testbench, seed, program, run in sorted(runs, key=lambda r: (r[2] is None, r[2] or "", r[0] != "tb_random", r[1])):
        if testbench == "tb_random":
            seeds.add(seed)
        for name, count in run.items():
            hits[name] += count
            examples.setdefault(name, {"testbench": testbench, "seed": seed, "program": program})
            if testbench == "tb_random":
                random_hits[name] += count

    def score(counts):
        hit = sum(counts[b] > 0 for b in REQUIRED)
        return {"hit": hit, "total": len(REQUIRED), "percent": round(100 * hit / len(REQUIRED), 2)}

    return {
        "total": score(hits),
        "random_only": score(random_hits),
        "missed": [b for b in REQUIRED if not hits[b]],
        "missed_by_random": [b for b in REQUIRED if not random_hits[b]],
        "excluded": {b: reason_excluded(b) for b in ALL_BINS if reason_excluded(b)},
        "hits": {b: hits[b] for b in REQUIRED},
        "examples": {b: examples[b] for b in REQUIRED if b in examples},  # a directed program if there is one, else a random one
        "random_programs": len(seeds),
    }


def failures(code, functional_report):
    """What is below its gate."""
    gated, bins = len(code["missed"]["gated"]), len(functional_report["missed"])
    return [f"{gated} line or branch points missed"] * (gated > 0) + [f"{bins} functional bins missed"] * (bins > 0)


def counted(path):
    """Random start values are not something a test did, a replay repeats a seed, and a bug is not our core."""
    return not {"replay", "bugs"} & set(path.relative_to(ROOT / "build").parts) and not path.parent.name.endswith("_random_init")


def main():
    data = sorted(str(p) for p in (ROOT / "build").rglob("coverage.dat") if counted(p))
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
    runs = [
        (path.parent.parent.name, int(path.parent.name.removeprefix("seed_")), line["program"], line["hits"])
        for path in sorted((ROOT / "build").rglob("functional.jsonl"))
        if counted(path)
        for line in map(json.loads, path.read_text().splitlines())
    ]
    summary["functional"] = bins = functional(runs)
    report.write("coverage", summary)
    for name, kinds in {**summary["files"], "TOTAL": summary["total"]}.items():
        print(Path(name).name, *(f"{kind} {c['hit']}/{c['total']}" for kind, c in kinds.items()), sep="  ")
    print(f"missed, gated: {len(summary['missed']['gated'])}", *summary["missed"]["gated"], sep="\n  ")
    print(f"missed, not gated: {len(summary['missed']['not_gated'])}, listed in reports/coverage.json")
    for label, key, missed in (("random programs alone", "random_only", "missed_by_random"), ("all", "total", "missed")):
        print(f"functional, {label}: {bins[key]['hit']}/{bins[key]['total']}", *(f"missed {b}" for b in bins[missed]), sep="\n  ")
    print(f"functional, excluded as impossible: {len(bins['excluded'])}")
    if failed := failures(summary, bins):
        sys.exit("coverage gate failed: " + ", ".join(failed))


if __name__ == "__main__":
    main()
