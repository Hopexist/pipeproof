from pathlib import Path

import cocotb

from asm import assemble
from lib.core_driver import run_program

PROGRAMS = Path(__file__).resolve().parent.parent / "programs"


def report(line):
    """test_core.py prints this file, because pytest hides the simulator's own output."""
    with open("results.txt", "a") as file:
        file.write(line + "\n")


STRAIGHT_LINE = ["arithmetic", "shifts_and_compares", "upper_immediates", "memory"]


@cocotb.test()
@cocotb.parametrize(name=STRAIGHT_LINE)
async def padded_with_nops(dut, name):
    """Three NOPs after each instruction: no forwarding, stall or flush is needed."""
    words = assemble((PROGRAMS / f"{name}.s").read_text())
    nop = assemble("nop")
    board = await run_program(dut, [w for word in words for w in [word, *nop * 3]])
    report(f"{name + ' (padded)':24} {board.retired:3} retired in {board.cycles:3} cycles")
