import os
import random
import re
from pathlib import Path

import cocotb
from cocotb import Param

from asm import assemble
from lib.core_driver import run_program
from model.isa import INSTRUCTIONS, decode

PROGRAMS = Path(__file__).resolve().parent.parent / "programs"


def report(line):
    """test_core.py prints this file, because pytest hides the simulator's own output."""
    with open("results.txt", "a") as file:
        file.write(line + "\n")


@cocotb.test()
@cocotb.parametrize(name=[Param(p.stem, p.stem) for p in sorted(PROGRAMS.glob("*.s"))])
async def directed(dut, name):
    source = (PROGRAMS / f"{name}.s").read_text()
    board = await run_program(dut, assemble(source), name=name)
    line = f"{name:24} {board.retired:3} retired in {board.cycles:3} cycles"
    hand_count = re.search(r"# hand count: cycles=(\d+) retired=(\d+)", source)
    if hand_count:
        cycles, retired = map(int, hand_count.groups())
        line += f"  CPI {board.cycles / board.retired:.3f}, hand count {retired} in {cycles}"
        assert (board.cycles, board.retired) == (cycles, retired), line
    report(line)


STRAIGHT_LINE = ["arithmetic", "shifts_and_compares", "upper_immediates", "memory"]


@cocotb.test()
@cocotb.parametrize(name=[Param(n, n) for n in STRAIGHT_LINE])
async def padded_with_nops(dut, name):
    """Three NOPs after each instruction: no forwarding, stall or flush is needed."""
    words = assemble((PROGRAMS / f"{name}.s").read_text())
    nop = assemble("nop")
    board = await run_program(dut, [w for word in words for w in [word, *nop * 3]])
    report(f"{name + ' (padded)':24} {board.retired:3} retired in {board.cycles:3} cycles")


def one_bit_from_legal():
    """Every instruction with each fixed bit of its encoding flipped, if that gives an illegal word."""
    rng, words = random.Random(int(os.environ["PIPEPROOF_SEED"])), {}
    for name, (_, mask, match) in INSTRUCTIONS.items():
        for bit in (bit for bit in range(32) if mask >> bit & 1):
            tries = [(match | rng.getrandbits(32) & ~mask) ^ 1 << bit for _ in range(20)]
            words |= {f"{name}_bit_{bit}": word for word in tries if decode(word) is None}
    return words


@cocotb.test()
@cocotb.parametrize(word=[Param(word, name) for name, word in one_bit_from_legal().items()])
async def illegal(dut, word):
    await run_program(dut, [*assemble("addi a0, zero, 1"), word, *assemble("addi a0, zero, 2\nsw a0, 0(zero)\necall")])
