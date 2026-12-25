import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

from lib.stimulus import seeded_rng


@cocotb.test()
async def only_reset(dut):
    """Garbage on the inputs, a reset, and the end. test_core.py checks that nothing counts as covered."""
    rng = seeded_rng()
    dut.rst_n.value = 0
    Clock(dut.clk, 10, unit="ns").start()
    for _ in range(5):
        dut.imem_rdata.value = rng.getrandbits(32)
        dut.dmem_rdata.value = rng.getrandbits(32)
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    await Timer(1, unit="ns")
