import cocotb
from cocotb.clock import Clock
from cocotb.triggers import Timer

from lib.core_driver import reset
from lib.stimulus import seeded_rng


@cocotb.test()
async def two_resets(dut):
    """Directed programs share one simulation, so each starts with a reset like the second one here."""
    rng = seeded_rng()
    Clock(dut.clk, 10, unit="ns").start()
    await reset(dut, rng)
    await Timer(1, unit="ns")  # coverage starts here
    await reset(dut, rng)
    await Timer(1, unit="ns")
