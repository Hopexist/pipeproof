import os
from pathlib import Path

import pytest
from cocotb_tools.runner import get_results, get_runner

ROOT = Path(__file__).resolve().parent.parent
SEED = os.environ.get("PIPEPROOF_SEED", "1")
BLOCKS = ["alu", "regfile", "imm_gen", "decoder", "branch_unit", "load_store_unit", "hazard_unit"]


@pytest.mark.parametrize("block", BLOCKS)
def test_block(block):
    out = ROOT / "build" / block
    runner = get_runner("verilator")
    runner.build(
        sources=[ROOT / "rtl" / "rv32_pkg.sv", ROOT / "rtl" / f"{block}.sv"],
        hdl_toplevel=block,
        build_dir=out,
        # These simulations are tiny: -O0 saves more compile time than it costs at run time.
        build_args=["--coverage", "--assert", "-Wall", "--x-initial", "unique", "-CFLAGS", "-O0"],
        timescale=("1ns", "1ps"),
        always=True,
    )
    results = runner.test(
        hdl_toplevel=block,
        test_module=f"tb_{block}",
        test_dir=out / f"seed_{SEED}",
        build_dir=out,
        plusargs=["+verilator+rand+reset+2", f"+verilator+seed+{SEED}"],
        extra_env={"PIPEPROOF_SEED": SEED},
    )
    ran, failed = get_results(results)
    assert ran > 0 and failed == 0
