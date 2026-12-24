import os
from pathlib import Path

from cocotb_tools.runner import get_results, get_runner

ROOT = Path(__file__).resolve().parent.parent
SEED = os.environ.get("PIPEPROOF_SEED", "1")


def run(testbench, capsys):
    out = ROOT / "build" / "core"
    test_dir = out / testbench / f"seed_{SEED}"
    test_dir.mkdir(parents=True, exist_ok=True)
    results_file = test_dir / "results.txt"
    results_file.write_text("")
    package = ROOT / "rtl" / "rv32_pkg.sv"
    runner = get_runner("verilator")
    runner.build(
        sources=[package, *sorted(set((ROOT / "rtl").glob("*.sv")) - {package}), ROOT / "tb" / "core_sva.sv"],
        hdl_toplevel="core",
        build_dir=out,
        build_args=["--coverage", "--assert", "-Wall", "--x-initial", "unique", "-CFLAGS", "-O0"],
        timescale=("1ns", "1ps"),
        always=True,
    )
    try:
        results = runner.test(
            hdl_toplevel="core",
            test_module=testbench,
            test_dir=test_dir,
            build_dir=out,
            plusargs=["+verilator+rand+reset+2", f"+verilator+seed+{SEED}"],
            extra_env={"PIPEPROOF_SEED": SEED},
        )
    finally:
        with capsys.disabled():
            print(f"\n{results_file.read_text()}", end="")
    ran, failed = get_results(results)
    assert ran > 0 and failed == 0


def test_directed(capsys):
    run("tb_core", capsys)


def test_rv32ui(capsys):
    """Needs 'make official' first, which builds the programs."""
    assert len(list((ROOT / "build" / "official" / "rv32ui").glob("*.text"))) >= 41, "run 'make official' first"
    run("tb_rv32ui", capsys)
