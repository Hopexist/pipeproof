"""Builds a design once and runs testbenches on that build."""

import os
from pathlib import Path

from cocotb_tools.runner import get_results, get_runner

ROOT = Path(__file__).resolve().parent.parent.parent
SEED = int(os.environ.get("PIPEPROOF_SEED", "1"))


def core_sources(rtl=ROOT / "rtl"):
    package = rtl / "rv32_pkg.sv"
    return [package, *sorted(set(rtl.glob("*.sv")) - {package}), ROOT / "tb" / "core_sva.sv"]


def build(top, sources, out=None, waves=False, bug=False):
    """bug: the RTL has a planted bug. Collect no coverage, and let lint only warn."""
    out = ROOT / "build" / (out or top)
    if not bug and "rst_n" in (ROOT / "rtl" / f"{top}.sv").read_text():
        sources = [*sources, ROOT / "tb" / "coverage_start.sv"]
    get_runner("verilator").build(
        sources=sources,
        hdl_toplevel=top,
        build_dir=out,
        defines={"TOP": top},
        build_args=["-Wno-fatal" if bug else "--coverage", "--assert", "-Wall", "--x-initial", "unique", "-CFLAGS", "-O0"]
        + (["--trace-fst", "--trace-structs"] if waves else []),
        waves=waves,
        timescale=("1ns", "1ps"),
        always=True,
    )
    return out


def simulate(top, testbench, seed=SEED, random_init=False, out=None, waves=False, log=False):
    """Run one testbench and return its directory.

    random_init starts every register at a random value, to expose a missing reset. Those runs
    never count towards coverage (see merge_coverage.py), because a random start value is not
    something a test did.
    """
    out = ROOT / "build" / (out or top)
    test_dir = out / testbench / f"seed_{seed}{'_random_init' if random_init else ''}"
    test_dir.mkdir(parents=True, exist_ok=True)
    for name in ("results.txt", "functional.jsonl", "traces.jsonl"):  # testbenches append to these
        (test_dir / name).unlink(missing_ok=True)
    results = get_runner("verilator").test(
        hdl_toplevel=top,
        hdl_toplevel_lang="verilog",
        test_module=testbench,
        test_dir=test_dir,
        build_dir=out,
        plusargs=[f"+verilator+rand+reset+{2 if random_init else 0}", f"+verilator+seed+{seed}"],
        extra_env={"PIPEPROOF_SEED": str(seed), "PIPEPROOF_RANDOM_INIT": str(int(random_init))},
        waves=waves,
        log_file=test_dir / "sim.log" if log else None,
    )
    ran, failed = get_results(results)
    assert ran > 0 and failed == 0, f"{testbench} seed {seed}, random_init={random_init}: {failed} of {ran} failed"
    return test_dir
