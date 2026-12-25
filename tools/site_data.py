"""Export what the website shows into web/public/data/. Run it after 'make test cov formal'.

Golden traces come from the Python model and native traces from the cocotb runs. Every number comes
from reports/ or from the tables in bugs/, and keeps the commit it came from.
"""

import json
import re
import sys
from dataclasses import astuple, fields
from pathlib import Path

import yaml

from asm import assemble
from disasm import disassemble
from model.isa import INSTRUCTIONS, decode
from model.rv32i import Retire, Rv32i

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "web" / "public" / "data"
TRACES = ROOT / "build" / "core" / "tb_core" / "seed_1" / "traces.jsonl"
SURVIVORS = ["X01", "X04", "X06"]  # the blind bugs that the first run of the whole-core tests missed
SUITES = ("random", "directed", "rv32ui")


def bugs():
    """The bugs that the site can plant: the 12 listed ones and the three survivors."""
    found = []
    for folder in (ROOT / "bugs", ROOT / "bugs" / "blind"):
        for bug in yaml.safe_load((folder / "catalogue.yaml").read_text(encoding="utf-8")):
            if folder.name == "bugs" or bug["id"] in SURVIVORS:
                found.append(bug | {"path": folder / f"{bug['id']}.patch"})
    return found


def reads(word):
    """Which register fields an instruction uses."""
    fmt = INSTRUCTIONS[decode(word)][0] if decode(word) else None
    return {"R": 3, "S": 3, "B": 3, "I": 1}.get(fmt, 0)  # bit 0 for rs1, bit 1 for rs2


def program(path):
    source = path.read_text(encoding="utf-8")
    words = assemble(source)
    return {
        "name": path.stem,
        "source": source,
        "words": words,
        "asm": [disassemble(word, 4 * i) for i, word in enumerate(words)],
        "reads": [reads(word) for word in words],
        "golden": [[int(value) for value in astuple(record)] for record in Rv32i(words).run(1000)],
    }


def source_of(text):
    """The run and the commit that a recorded output names in its header."""
    return {
        "run": re.search(r"https://github\.com/\S+/actions/runs/\d+", text)[0],
        "commit": re.search(r"commit ([0-9a-f]{7,})", text)[1],
    }


def bug_table(path):
    """Parse the recorded output of 'make bugs'."""
    text = path.read_text(encoding="utf-8")
    first, second = text.split("first thing to notice each bug\n")
    rows = {}
    for line in re.findall(r"^[BXY]\d\d .*", first, re.MULTILINE):
        cells = dict(zip(SUITES, (line[5:41].strip(), line[42:82].strip(), line[83:111].strip())))
        rows[line[:3]] = {suite: {"where": cell} for suite, cell in cells.items()}
    for line in re.findall(r"^[BXY]\d\d .*", second, re.MULTILINE):
        for suite, by in re.findall(r"(\w+): (.*?)(?: \| (?=directed: |rv32ui: )|$)", line[5:]):
            rows[line[:3]][suite]["by"] = by
    caught, total, by_random = map(int, re.search(r"caught (\d+) of (\d+), by random programs alone (\d+)", second).groups())
    if len(rows) != total or any(set(row) != set(SUITES) or any(len(c) != 2 for c in row.values()) for row in rows.values()):
        raise ValueError(f"{path} does not look like the output of 'make bugs'")
    return source_of(text) | {"caught": caught, "total": total, "byRandom": by_random, "rows": rows}


def block_tests(path):
    """For each bug, the block tests that failed and the first thing they said."""
    text = path.read_text(encoding="utf-8")
    rows = {}
    for bug in SURVIVORS:
        failed = re.findall(rf"^{bug} FAILED \S+\[(\w+)\]", text, re.MULTILINE)
        message = re.search(rf"^{bug} AssertionError: PIPEPROOF_SEED=1 (.*)", text, re.MULTILINE)
        rows[bug] = {"failed": failed, "message": message[1]}
    return source_of(text) | {"rows": rows}


def report(name):
    path = ROOT / "reports" / f"{name}.json"
    if not path.exists():
        sys.exit(f"{path} is missing. Run 'make test cov formal' first, or unpack the 'reports' artifact of a CI run here.")
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    programs = [program(path) for path in sorted((ROOT / "programs").glob("*.s"))]
    coverage = report("coverage")
    native = {run["program"]: run["trace"] for run in map(json.loads, TRACES.read_text(encoding="utf-8").splitlines())}
    if native.keys() != {p["name"] for p in programs}:
        sys.exit(f"{TRACES} does not hold one trace for each program. Run 'make test' again.")
    files = {
        "programs": {"fields": [field.name for field in fields(Retire)], "programs": programs},
        "native": {"commit": coverage["commit"], "traces": native},
        "results": {
            "coverage": coverage,
            "formal": report("formal"),
            "bugs": [
                {k: bug[k] for k in ("id", "title", "file", "trigger") if k in bug} | {"patch": bug["path"].read_text(encoding="utf-8")}
                for bug in bugs()
            ],
            "listed": bug_table(ROOT / "bugs" / "after_fix.txt"),
            "blindFirst": bug_table(ROOT / "bugs" / "blind" / "first_run.txt"),
            "blindAfter": bug_table(ROOT / "bugs" / "blind" / "after_fix.txt"),
            "secondRound": bug_table(ROOT / "bugs" / "fresh" / "ci_run.txt"),
            "blockTests": block_tests(ROOT / "bugs" / "blind" / "block_tests.txt"),
        },
        "sources": {p.name: p.read_text(encoding="utf-8") for p in sorted((ROOT / "reports" / "annotated").glob("*.sv"))},
    }
    OUT.mkdir(parents=True, exist_ok=True)
    for name, data in files.items():
        (OUT / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    print(f"{len(programs)} programs, {sum(map(len, native.values()))} native records, {len(files['sources'])} source files")


if __name__ == "__main__":
    main()
