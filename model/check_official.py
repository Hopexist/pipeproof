"""Checks against tools we did not write. Run through 'make official', which builds the inputs first."""

import struct
from pathlib import Path

import pytest

from asm import assemble
from model.isa import decode
from model.rv32i import Rv32i

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build" / "official"
SOURCES = {p.stem for p in (BUILD / "riscv-tests/isa/rv32ui").glob("*.S")} - {"fence_i", "ma_data"}
DATA_BASE = 0x10000


def words(path):
    raw = path.read_bytes()
    return list(struct.unpack(f"<{len(raw) // 4}I", raw))


def test_the_whole_suite_was_built():
    assert len(SOURCES) >= 41
    assert {p.stem for p in (BUILD / "rv32ui").glob("*.text")} == SOURCES


@pytest.mark.parametrize("name", sorted(SOURCES))
def test_model_passes_rv32ui(name):
    data = BUILD / "rv32ui" / f"{name}.data"
    memory = {DATA_BASE + i: byte for i, byte in enumerate(data.read_bytes())} if data.exists() else {}
    cpu = Rv32i(words(BUILD / "rv32ui" / f"{name}.text"), memory)
    *_, last = cpu.run(100_000)
    assert decode(last.insn) == "ecall", f"stopped at pc={last.pc:#x} on {last.insn:#010x}"
    assert cpu.regs[10] == 42, f"rv32ui test number {cpu.regs[3]} failed"


@pytest.mark.parametrize("path", sorted((ROOT / "programs").glob("*.s")), ids=lambda p: p.stem)
def test_assembler_matches_gnu_as(path):
    assert assemble(path.read_text()) == words(BUILD / "directed" / f"{path.stem}.text")
