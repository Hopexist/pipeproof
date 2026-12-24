"""A small RV32I assembler: labels, .word, and the pseudo-instructions li, mv, j, nop, ret, beqz."""

import re

from model.isa import BRANCHES, INSTRUCTIONS, LOADS, STORES, signed

ABI_NAMES = "zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6"
REGISTERS = {name: i for i, name in enumerate(ABI_NAMES.split())} | {f"x{i}": i for i in range(32)} | {"fp": 8}
SHIFTS = {"slli", "srli", "srai"}


class AsmError(ValueError):
    pass


def register(text):
    if text not in REGISTERS:
        raise AsmError(f"unknown register {text!r}")
    return REGISTERS[text]


def number(text, low, high):
    try:
        value = int(text, 0)
    except ValueError:
        raise AsmError(f"expected a number, got {text!r}") from None
    if not low <= value <= high:
        raise AsmError(f"{text} is outside {low}..{high}")
    return value


def expand(name, args):
    """Rewrite pseudo-instructions the way GNU as does."""
    match name, args:
        case "nop", []:
            return [("addi", ["x0", "x0", "0"])]
        case "ret", []:
            return [("jalr", ["x0", "0(ra)"])]
        case "mv", [rd, rs]:
            return [("addi", [rd, rs, "0"])]
        case "j", [label]:
            return [("jal", ["x0", label])]
        case "jal", [label]:
            return [("jal", ["ra", label])]
        case "beqz", [rs, label]:
            return [("beq", [rs, "x0", label])]
        case "li", [rd, text]:
            value = signed(number(text, -(1 << 31), (1 << 32) - 1))
            low = signed(value, 12)
            if value == low:
                return [("addi", [rd, "x0", str(low)])]
            upper = ("lui", [rd, str((value - low) >> 12 & 0xFFFFF)])
            return [upper, ("addi", [rd, rd, str(low)])] if low else [upper]
    return [(name, args)]


def offset(label, labels, pc, bits):
    if label not in labels:
        raise AsmError(f"unknown label {label!r}")
    return number(str(labels[label] - pc), -(1 << bits - 1), (1 << bits - 1) - 2)


def encode(name, args, pc, labels):
    if name == ".word":
        (text,) = args
        return number(text, -(1 << 31), (1 << 32) - 1) & 0xFFFF_FFFF
    if name not in INSTRUCTIONS:
        raise AsmError(f"unknown instruction {name!r}")
    fmt, _, word = INSTRUCTIONS[name]

    if name in LOADS | STORES | {"jalr"}:
        reg, address = args
        parts = re.fullmatch(r"(.+)\((\w+)\)", address)
        if not parts:
            raise AsmError(f"expected offset(register), got {address!r}")
        imm, base = number(parts[1], -2048, 2047), register(parts[2])
        word |= base << 15
        if fmt == "S":
            return word | (imm >> 5 & 0x7F) << 25 | register(reg) << 20 | (imm & 0x1F) << 7
        return word | (imm & 0xFFF) << 20 | register(reg) << 7
    if name in BRANCHES:
        rs1, rs2, label = args
        imm = offset(label, labels, pc, 13)
        word |= (imm >> 12 & 1) << 31 | (imm >> 5 & 0x3F) << 25 | (imm >> 1 & 0xF) << 8 | (imm >> 11 & 1) << 7
        return word | register(rs2) << 20 | register(rs1) << 15
    if fmt == "J":
        rd, label = args
        imm = offset(label, labels, pc, 21)
        word |= (imm >> 20 & 1) << 31 | (imm >> 1 & 0x3FF) << 21 | (imm >> 11 & 1) << 20 | (imm >> 12 & 0xFF) << 12
        return word | register(rd) << 7
    if fmt == "U":
        rd, imm = args
        return word | number(imm, 0, 0xFFFFF) << 12 | register(rd) << 7
    if fmt == "R":
        rd, rs1, rs2 = args
        return word | register(rs2) << 20 | register(rs1) << 15 | register(rd) << 7
    if fmt == "I":
        rd, rs1, imm = args
        value = number(imm, 0, 31) if name in SHIFTS else number(imm, -2048, 2047)
        return word | (value & 0xFFF) << 20 | register(rs1) << 15 | register(rd) << 7
    () = args
    return word | 0x0FF0_0000 if name == "fence" else word  # plain FENCE means "fence iorw, iorw"


def assemble(source):
    """Return the program's words. The first one goes to address 0."""
    labels, items = {}, []
    line_number = 0
    try:
        for line_number, line in enumerate(source.splitlines(), 1):
            text = line.split("#")[0].strip()
            while match := re.match(r"([A-Za-z_]\w*):\s*", text):
                if match[1] in labels:
                    raise AsmError(f"label {match[1]!r} is defined twice")
                labels[match[1]] = 4 * len(items)
                text = text[match.end() :]
            if text:
                name, _, rest = text.partition(" ")
                args = [a.strip() for a in rest.split(",")] if rest.strip() else []
                items += [(line_number, *item) for item in expand(name, args)]
        words = []
        for line_number, name, args in items:
            words.append(encode(name, args, 4 * len(words), labels))
        return words
    except AsmError as error:
        raise AsmError(f"line {line_number}: {error}") from None
    except ValueError:  # an operand list of the wrong length failed to unpack
        raise AsmError(f"line {line_number}: wrong number of operands") from None
