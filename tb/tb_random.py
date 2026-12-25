import os

import cocotb

from lib.core_driver import run_program
from lib.generator import generate


@cocotb.test()
async def random_program(dut):
    """The program depends on PIPEPROOF_SEED alone."""
    program = generate(int(os.environ["PIPEPROOF_SEED"]))
    with open("program.s", "w") as file:
        file.write(program.source + "\n")
    board = await run_program(dut, program.words, program.data)
    with open("results.txt", "a") as file:
        file.write(f"{board.retired} {board.cycles}\n")
