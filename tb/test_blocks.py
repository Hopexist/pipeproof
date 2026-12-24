import pytest

from lib.simulate import ROOT, build, simulate

BLOCKS = ["alu", "regfile", "imm_gen", "decoder", "branch_unit", "load_store_unit", "hazard_unit"]


@pytest.mark.parametrize("block", BLOCKS)
def test_block(block):
    build(block, [ROOT / "rtl" / "rv32_pkg.sv", ROOT / "rtl" / f"{block}.sv"])
    simulate(block, f"tb_{block}")
    simulate(block, f"tb_{block}", random_init=True)
