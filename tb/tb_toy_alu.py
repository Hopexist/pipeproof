import os
import random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

MASK = 0xFFFF_FFFF
CORNERS = [0, 1, MASK, 0x7FFF_FFFF, 0x8000_0000]


@cocotb.test()
async def add_and_sub_match_reference(dut):
    seed = int(os.environ["PIPEPROOF_SEED"])
    dut._log.info("seed=%d", seed)
    rng = random.Random(seed)

    dut.rst_n.value = 0
    dut.op.value = 0
    dut.a.value = 1
    dut.b.value = 1
    Clock(dut.clk, 10, unit="ns").start()
    for _ in range(2):
        await FallingEdge(dut.clk)
    assert dut.result.value.to_unsigned() == 0, "reset did not clear result"
    dut.rst_n.value = 1

    cases = [(op, a, b) for op in (0, 1) for a in CORNERS for b in CORNERS]
    cases += [(rng.getrandbits(1), rng.getrandbits(32), rng.getrandbits(32)) for _ in range(500)]
    for op, a, b in cases:
        dut.op.value, dut.a.value, dut.b.value = op, a, b
        await FallingEdge(dut.clk)
        expected = (a - b if op else a + b) & MASK
        actual = dut.result.value.to_unsigned()
        assert actual == expected, (
            f"seed={seed} op={op} a={a:#010x} b={b:#010x}: got {actual:#010x}, expected {expected:#010x}"
        )
