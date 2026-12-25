"""Plant each bug from a catalogue in a copy of rtl/ and see which tests notice: make bugs

A bug counts as caught only if it builds and a scoreboard comparison or an assertion then fails.
Build failures, crashes and timeouts are reported as what they are, never as a catch.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Semaphore

import yaml

from lib.simulate import ROOT, build, core_sources, simulate

SUITES = {"random": "tb_random", "directed": "tb_core", "rv32ui": "tb_rv32ui"}
SEEDS = int(os.environ.get("SEEDS", "500"))
RANDOM_INIT_SEEDS = 20  # as in tb/test_core.py
CPUS = os.cpu_count()
SLOTS = Semaphore(CPUS)
MIN_BY_RANDOM = {"bugs": 8}  # an exit criterion in PLAN.md
TIMEOUT = 120  # seconds for one simulation; the longest normal one takes about 10

FAILURE = re.compile(
    r"Mismatch: cycle (?P<cycle>\d+): (?P<reason>.*)"
    r"|\[(?P<time>\d+)\] %Error: \S+ Assertion failed in \S*\.(?P<sva>a_\w+)"
    r"|AssertionError: (?P<python>.*)"
)
RUNNING = re.compile(r"([\d.]+)ns .*running \S*?(?:name=)?(\w+) \(\d+/\d+\)")


def classify(error, log):
    """What a failed simulation means: {"outcome": caught, timeout or error, ...}."""
    if re.search(r"return code: (124|137)$", error):
        return {"outcome": "timeout", "by": f"stopped after {TIMEOUT} s"}
    for found in FAILURE.finditer(log):
        raised_in = re.findall(r'File "(.*)", line', log[: found.start()])[-1:]
        if not (found["python"] and raised_in and raised_in[0].endswith("coverage.py")):
            break
        error = f"coverage bookkeeping, not a check of the CPU: {found['python']}"
    else:
        return {"outcome": "error", "by": error}
    started, program = [*RUNNING.finditer(log, 0, found.start())][-1].groups()
    result = {"outcome": "caught", "program": program, "cycle": None}
    if found["sva"]:
        # Time is in ps. The clock rises every 10 ns, and the first cycle ends 20 ns into the test.
        cycle = round((int(found["time"]) / 1000 - float(started)) / 10) - 1
        return result | {"by": f"assertion {found['sva']}", "cycle": cycle}
    if found["python"]:
        return result | {"by": f"testbench assertion: {found['python']}"}
    return result | {"by": f"scoreboard: {found['reason']}", "cycle": int(found["cycle"])}


def run_one(out, testbench, seed, random_init):
    """Return None if the simulation passed."""
    try:
        with SLOTS:
            simulate("core", testbench, seed=seed, random_init=random_init, out=out, log=True)
    except (Exception, SystemExit) as error:
        directory = ROOT / "build" / out / testbench / f"seed_{seed}{'_random_init' * random_init}"
        log = directory / "sim.log"
        result = classify(str(error), log.read_text() if log.exists() else "")
        return result | {"seed": seed, "random_init": random_init}


def run_suite(out, suite):
    """Stop at the first catch. For random programs that is the lowest seed that catches the bug."""
    jobs = [(1, False), (1, True)]
    if suite == "random":
        jobs = [(s, False) for s in range(1, SEEDS + 1)] + [(s, True) for s in range(1, min(SEEDS, RANDOM_INIT_SEEDS) + 1)]
    odd = None
    with ThreadPoolExecutor(CPUS) as pool:
        for i in range(0, len(jobs), CPUS):
            for result in pool.map(lambda job: run_one(out, SUITES[suite], *job), jobs[i : i + CPUS]):
                if result and result["outcome"] in ("caught", "timeout"):
                    return result
                odd = odd or result
    return odd or {"outcome": "survived", "by": f"{len(jobs)} runs passed"}


def run_bug(name, patch=None):
    """Build a copy of rtl/ with the patch, and run every suite on it."""
    out = f"bugs/{name}"
    copy = ROOT / "build" / out / "src"
    shutil.rmtree(ROOT / "build" / out, ignore_errors=True)
    shutil.copytree(ROOT / "rtl", copy / "rtl")
    try:
        if patch:
            subprocess.run(["patch", "-p1", "--fuzz=0", "-i", str(patch)], cwd=copy, check=True, capture_output=True)
        with SLOTS:
            build("core", core_sources(copy / "rtl"), out=out, bug=True)
    except (Exception, SystemExit) as error:
        return dict.fromkeys(SUITES, {"outcome": "error", "by": f"does not build: {error}"})
    return {suite: run_suite(out, suite) for suite in SUITES}


def cell(result):
    if result["outcome"] != "caught":
        return result["outcome"].upper()
    where = f"seed {result['seed']}" if result["program"] == "random_program" else result["program"]
    cycle = "" if result["cycle"] is None else f", cycle {result['cycle']}"
    return where + cycle + (" (random start)" if result["random_init"] else "")


def main(catalogue):
    os.environ["SIM_CMD_PREFIX"] = f"timeout -k 5 {TIMEOUT}"  # cocotb puts this before the simulator
    if len([*(ROOT / "build" / "official" / "rv32ui").glob("*.text")]) < 41:
        sys.exit("The rv32ui programs are missing. Run 'make official' first.")
    folder = Path(catalogue).resolve()
    bugs = yaml.safe_load((folder / "catalogue.yaml").read_text(encoding="utf-8"))
    start = time.monotonic()
    clean = run_bug("clean")
    print("unmodified core:", *(f"{s} {r['outcome']} ({r['by']})" for s, r in clean.items()), sep="\n  ", flush=True)
    if any(r["outcome"] != "survived" for r in clean.values()):
        sys.exit("The unmodified core must pass before a planted bug means anything.")
    with ThreadPoolExecutor(CPUS) as pool:
        results = list(pool.map(lambda bug: run_bug(bug["id"], folder / f"{bug['id']}.patch"), bugs))
    minutes = (time.monotonic() - start) / 60

    print("\nWhole-core tests only. SURVIVED says nothing about the block tests in 'make unit'.")
    print(f"\n{'':4} {'random':36} {'directed':40} {'rv32ui':28} bug")
    for bug, suites in zip(bugs, results):
        print(f"{bug['id']:4} {cell(suites['random']):36} {cell(suites['directed']):40} {cell(suites['rv32ui']):28} {bug['title']}")
    print("\nfirst thing to notice each bug")
    for bug, suites in zip(bugs, results):
        print(f"{bug['id']:4}", " | ".join(f"{s}: {r['by']}" for s, r in suites.items()))

    caught = [any(r["outcome"] == "caught" for r in suites.values()) for suites in results]
    by_random = sum(suites["random"]["outcome"] == "caught" for suites in results)
    odd = [b["id"] for b, s in zip(bugs, results) if any(r["outcome"] in ("error", "timeout") for r in s.values())]
    print(f"\ncaught {sum(caught)} of {len(bugs)}, by random programs alone {by_random}, errors or timeouts: {odd or 'none'}")
    print(f"took {minutes:.1f} min with up to {SEEDS} seeds per bug")
    reports = ROOT / "reports"
    reports.mkdir(exist_ok=True)
    report = {"seeds": SEEDS, "clean": clean, "bugs": [bug | {"results": r} for bug, r in zip(bugs, results)]}
    (reports / f"{folder.name}.json").write_text(json.dumps(report, indent=2) + "\n")
    if odd or not all(caught) or by_random < MIN_BY_RANDOM.get(folder.name, 0):
        sys.exit("not good enough: see the table")


if __name__ == "__main__":
    main(sys.argv[1])
