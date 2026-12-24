"""RV32I disassembler, for failure reports. Branch and jump targets are absolute addresses."""

from asm import ABI_NAMES, SHIFTS
from model.isa import INSTRUCTIONS, LOADS, MASK32, bits, decode, immediate, signed

NAMES = ABI_NAMES.split()


def disassemble(word, pc):
    name = decode(word)
    if name is None:
        return f".word {word:#010x}"
    fmt = INSTRUCTIONS[name][0]
    if fmt is None:
        return name
    rd, rs1, rs2 = (NAMES[bits(word, low + 4, low)] for low in (7, 15, 20))
    if fmt == "R":
        return f"{name} {rd}, {rs1}, {rs2}"
    imm = signed(immediate(word, fmt))
    if name in SHIFTS:
        return f"{name} {rd}, {rs1}, {imm & 31}"
    if name in LOADS or name == "jalr":
        return f"{name} {rd}, {imm}({rs1})"
    if fmt == "I":
        return f"{name} {rd}, {rs1}, {imm}"
    if fmt == "S":
        return f"{name} {rs2}, {imm}({rs1})"
    if fmt == "U":
        return f"{name} {rd}, {bits(word, 31, 12):#x}"
    target = f"{pc + imm & MASK32:#x}"
    return f"{name} {rs1}, {rs2}, {target}" if fmt == "B" else f"{name} {rd}, {target}"
