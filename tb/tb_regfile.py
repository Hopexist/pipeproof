import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge, Timer

from model.isa import MASK32
from lib.stimulus import check, seeded_rng


async def cycle(dut, model, wen, rd, wdata, rs1, rs2):
    """Drive one cycle, check both reads before the clock edge, then update the model."""
    dut.rd_wen.value, dut.rd_addr.value, dut.rd_wdata.value = wen, rd, wdata
    dut.rs1_addr.value, dut.rs2_addr.value = rs1, rs2
    if wen and rd:
        model[rd] = wdata  # a read in the write cycle already returns the new value
    await Timer(1, unit="ns")
    check(dut, f"wen={wen} rd={rd} rs1={rs1} rs2={rs2}", rs1_rdata=model[rs1], rs2_rdata=model[rs2])
    await FallingEdge(dut.clk)


async def reset(dut):
    dut.rst_n.value = 0
    dut.rd_wen.value = 0
    dut.rd_addr.value = dut.rd_wdata.value = dut.rs1_addr.value = dut.rs2_addr.value = 0
    Clock(dut.clk, 10, unit="ns").start()
    for _ in range(2):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    return [0] * 32


@cocotb.test()
async def reset_clears_every_register(dut):
    model = await reset(dut)
    for r in range(32):
        await cycle(dut, model, 0, 0, 0, r, 31 - r)


@cocotb.test()
async def x0_ignores_writes(dut):
    model = await reset(dut)
    await cycle(dut, model, 1, 0, MASK32, 0, 0)
    await cycle(dut, model, 0, 0, 0, 0, 0)


@cocotb.test()
async def every_register_holds_its_own_value(dut):
    model = await reset(dut)
    for r in range(32):
        await cycle(dut, model, 1, r, 0xA5A5_0000 + r, r, r)
    for r in range(32):
        await cycle(dut, model, 0, r, MASK32, r, 31 - r)


@cocotb.test()
async def random_traffic(dut):
    rng = seeded_rng()
    model = await reset(dut)
    for _ in range(5000):
        # Few registers, so reads often hit the register being written.
        rd, rs1, rs2 = (rng.choice([0, 1, 2, 3, rng.randrange(32)]) for _ in range(3))
        await cycle(dut, model, rng.getrandbits(1), rd, rng.getrandbits(32), rs1, rs2)
