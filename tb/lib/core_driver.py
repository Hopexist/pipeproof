"""Runs a program on the core, with both memories in Python, and scores every cycle."""

import json
import os
from dataclasses import astuple, fields

from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from lib.coverage import Collector, Pipe
from lib.scoreboard import Scoreboard
from lib.stimulus import seeded_rng, unsigned
from model.rv32i import Retire

DRAIN = 10  # cycles watched after the trap, when nothing more may happen


def lanes(mask):
    return sum(0xFF << 8 * i for i in range(4) if mask >> i & 1)


def retired(dut):
    if not unsigned(dut.retire_valid):
        return None
    return Retire(
        order=unsigned(dut.retire_order),
        insn=unsigned(dut.retire_insn),
        pc=unsigned(dut.retire_pc),
        next_pc=unsigned(dut.retire_next_pc),
        rd_addr=unsigned(dut.retire_rd_addr),
        rd_wdata=unsigned(dut.retire_rd_wdata),
        mem_addr=unsigned(dut.retire_mem_addr),
        mem_rmask=unsigned(dut.retire_mem_rmask),
        mem_wmask=unsigned(dut.retire_mem_wmask),
        mem_rdata=unsigned(dut.retire_mem_rdata),
        mem_wdata=unsigned(dut.retire_mem_wdata),
        trap=bool(unsigned(dut.retire_trap)),
    )


async def reset(dut, rng):
    """Two cycles in reset, with garbage on the inputs, or 0 if the run counts towards coverage."""
    garbage = [rng.getrandbits(32) for _ in range(2)]
    dut.rst_n.value = 0
    dut.imem_rdata.value, dut.dmem_rdata.value = garbage if os.environ["PIPEPROOF_RANDOM_INIT"] == "1" else (0, 0)
    for _ in range(2):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1


async def run_program(dut, program, data=None, name=None):
    """Return the scoreboard of a finished run. Any difference from the model raises Mismatch.

    A run with a name also saves what the core retired, and when, for the website.

    Outputs are sampled and inputs driven on the falling edge. Both addresses come straight
    from registers, so they are stable by then.
    """
    rng = seeded_rng()
    board, collector = Scoreboard(program, data), Collector()
    pipe = [getattr(dut, field.name) for field in fields(Pipe)]
    dmem = dict(data or {})
    Clock(dut.clk, 10, unit="ns").start()
    await reset(dut, rng)

    cycle, last, trace = 0, None, []
    while True:
        cycle += 1
        pc = unsigned(dut.imem_addr)
        assert pc % 4 == 0, f"fetch from misaligned address {pc:#x}"
        dut.imem_rdata.value = program[pc // 4] if pc // 4 < len(program) else 0

        address, rmask, wmask = (unsigned(s) for s in (dut.dmem_addr, dut.dmem_rmask, dut.dmem_wmask))
        access, word = None, rng.getrandbits(32)  # garbage unless the core asked to read
        if rmask | wmask:
            wdata = unsigned(dut.dmem_wdata) & lanes(wmask)
            access = (address, rmask, wmask, wdata)
            dmem |= {address + i: wdata >> 8 * i & 0xFF for i in range(4) if wmask >> i & 1}
            if rmask:
                word = sum(dmem.get(address + i, 0) << 8 * i for i in range(4))
        dut.dmem_rdata.value = word

        record = retired(dut)
        if record:
            trace.append([cycle, *map(int, astuple(record))])
        board.step(cycle, record, access)
        collector.step(cycle, record, Pipe(*map(unsigned, pipe)))
        if board.done and last is None:
            last = cycle + DRAIN
        if cycle == last:
            break
        await FallingEdge(dut.clk)

    board.finish([unsigned(dut.regfile_i.regs[i]) for i in range(32)], dmem)
    with open("functional.jsonl", "a") as file:
        file.write(json.dumps({"program": name, "hits": collector.hits}) + "\n")
    if name:
        with open("traces.jsonl", "a") as file:
            file.write(json.dumps({"program": name, "trace": trace}) + "\n")
    return board
