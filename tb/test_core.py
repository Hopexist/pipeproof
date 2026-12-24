import os
import re
import time
from concurrent.futures import ThreadPoolExecutor

import pytest

from lib.simulate import ROOT, build, core_sources, simulate
from merge_coverage import kind_of, parse

FIRST_SEED, SEEDS = int(os.environ.get("FIRST_SEED", "1")), int(os.environ.get("SEEDS", "20"))
RANDOM_INIT_SEEDS = 20  # a missing reset breaks nearly every program, so a few are enough


@pytest.fixture(scope="session", autouse=True)
def core():
    """One build, shared by every test and every seed."""
    build("core", core_sources())


def run(testbench, capsys):
    for random_init in (False, True):
        results = simulate("core", testbench, random_init=random_init) / "results.txt"
        if not random_init:
            with capsys.disabled():
                print(f"\n{results.read_text()}", end="")


def test_directed(capsys):
    run("tb_core", capsys)


def test_rv32ui(capsys):
    """Needs 'make official' first, which builds the programs."""
    assert len(list((ROOT / "build" / "official" / "rv32ui").glob("*.text"))) >= 41, "run 'make official' first"
    run("tb_rv32ui", capsys)


def test_nothing_is_covered_before_reset_ends(capsys):
    data = simulate("core", "tb_reset") / "coverage.dat"
    early = [f"{f['f']}:{f['l']} {kind_of(f)} {f['o']}" for f, count in parse(data.read_text()) if count]
    data.unlink()
    with capsys.disabled():
        print(f"\npoints covered by reset alone: {len(early)}", *early[:12], sep="\n  ")
    assert not early


def run_seed(job):
    """Return what went wrong, or None."""
    seed, random_init = job
    try:
        simulate("core", "tb_random", seed=seed, random_init=random_init, log=True)
    except (Exception, SystemExit) as error:
        log = ROOT / "build" / "core" / "tb_random" / f"seed_{seed}{'_random_init' * random_init}" / "sim.log"
        text = log.read_text() if log.exists() else ""
        details = re.search(r"^.*(?:Mismatch: |Assertion failed|AssertionError: )(?:.*\n){1,14}", text, re.MULTILINE)
        start = "random start values" if random_init else "start values 0"
        return f"SEED {seed} FAILED ({start}). To replay: make replay SEED={seed}\n{details[0] if details else error}"


def test_random(capsys):
    seeds = range(FIRST_SEED, FIRST_SEED + SEEDS)
    jobs = [(seed, False) for seed in seeds] + [(seed, True) for seed in seeds[:RANDOM_INIT_SEEDS]]
    start = time.monotonic()
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        failed = [message for message in pool.map(run_seed, jobs) if message]
    with capsys.disabled():
        print(f"\nrandom: seeds {seeds[0]}..{seeds[-1]}, {len(jobs)} runs in {time.monotonic() - start:.1f} s, {len(failed)} failed")
        print(*failed[:5], sep="\n")
    assert not failed
