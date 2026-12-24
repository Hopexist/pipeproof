from pathlib import Path

from cocotb_tools.runner import get_results, get_runner

ROOT = Path(__file__).resolve().parent.parent
SEED = 1


def test_toy_alu():
    out = ROOT / "build" / "toy_alu"
    runner = get_runner("verilator")
    runner.build(
        sources=[ROOT / "rtl" / "toy_alu.sv"],
        hdl_toplevel="toy_alu",
        build_dir=out,
        build_args=["--coverage", "--assert", "-Wall", "--x-initial", "unique"],
        timescale=("1ns", "1ps"),
        always=True,
    )
    results = runner.test(
        hdl_toplevel="toy_alu",
        test_module="tb_toy_alu",
        test_dir=out / f"seed_{SEED}",
        build_dir=out,
        plusargs=["+verilator+rand+reset+2", f"+verilator+seed+{SEED}"],
        extra_env={"PIPEPROOF_SEED": str(SEED)},
    )
    ran, failed = get_results(results)
    assert ran > 0 and failed == 0
