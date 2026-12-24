import struct
from pathlib import Path

import cocotb
from cocotb import Param

from lib.core_driver import run_program

BUILD = Path(__file__).resolve().parent.parent / "build" / "official" / "rv32ui"
DATA_BASE = 0x10000


@cocotb.test()
@cocotb.parametrize(name=[Param(p.stem, p.stem) for p in sorted(BUILD.glob("*.text"))])
async def rv32ui(dut, name):
    raw = (BUILD / f"{name}.text").read_bytes()
    data = BUILD / f"{name}.data"
    memory = {DATA_BASE + i: byte for i, byte in enumerate(data.read_bytes())} if data.exists() else {}
    board = await run_program(dut, struct.unpack(f"<{len(raw) // 4}I", raw), memory)
    a0 = dut.regfile_i.regs[10].value.to_unsigned()
    assert a0 == 42, f"rv32ui {name} reported a failure: a0={a0}"
    with open("results.txt", "a") as file:
        file.write(f"PASS rv32ui {name:8} {board.retired:4} retired in {board.cycles:4} cycles\n")
