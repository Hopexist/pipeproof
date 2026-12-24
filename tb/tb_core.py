import re
from pathlib import Path

import cocotb

from asm import assemble
from lib.core_driver import run_program

PROGRAMS = Path(__file__).resolve().parent.parent / "programs"


# Programs the pipeline can run so far; the rest need a later build step.
READY = [
    "arithmetic",
    "shifts_and_compares",
    "upper_immediates",
    "x0_write",
    "cpi_straight",
    "memory",
    "load_store",
    "double_write",
    "cpi_load_use",
    "branches",
    "loop_and_calls",
    "load_branch",
    "flushed_traps",
    "stall_behind_branch",
    "cpi_loop",
]


def report(line):
    """test_core.py prints this file, because pytest hides the simulator's own output."""
    with open("results.txt", "a") as file:
        file.write(line + "\n")


@cocotb.test()
@cocotb.parametrize(name=READY)
async def directed(dut, name):
    source = (PROGRAMS / f"{name}.s").read_text()
    board = await run_program(dut, assemble(source))
    line = f"{name:24} {board.retired:3} retired in {board.cycles:3} cycles"
    hand_count = re.search(r"# hand count: cycles=(\d+) retired=(\d+)", source)
    if hand_count:
        cycles, retired = map(int, hand_count.groups())
        line += f"  CPI {board.cycles / board.retired:.3f}, hand count {retired} in {cycles}"
        assert (board.cycles, board.retired) == (cycles, retired), line
    report(line)


STRAIGHT_LINE = ["arithmetic", "shifts_and_compares", "upper_immediates", "memory"]


@cocotb.test()
@cocotb.parametrize(name=STRAIGHT_LINE)
async def padded_with_nops(dut, name):
    """Three NOPs after each instruction: no forwarding, stall or flush is needed."""
    words = assemble((PROGRAMS / f"{name}.s").read_text())
    nop = assemble("nop")
    board = await run_program(dut, [w for word in words for w in [word, *nop * 3]])
    report(f"{name + ' (padded)':24} {board.retired:3} retired in {board.cycles:3} cycles")
