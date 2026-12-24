"""RV32I encodings, transcribed from the RISC-V unprivileged spec (RV32I listing), not from rtl/."""

MASK32 = 0xFFFF_FFFF
CORNERS = [0, 1, MASK32, 0x7FFF_FFFF, 0x8000_0000]

_R, _I, _S, _B, _U, _J = "RISBUJ"
_F3, _F7_F3 = 0x0000_707F, 0xFE00_707F

# name: (format, mask, match)
INSTRUCTIONS = {
    "lui": (_U, 0x7F, 0x37),
    "auipc": (_U, 0x7F, 0x17),
    "jal": (_J, 0x7F, 0x6F),
    "jalr": (_I, _F3, 0x67),
    "beq": (_B, _F3, 0x0063),
    "bne": (_B, _F3, 0x1063),
    "blt": (_B, _F3, 0x4063),
    "bge": (_B, _F3, 0x5063),
    "bltu": (_B, _F3, 0x6063),
    "bgeu": (_B, _F3, 0x7063),
    "lb": (_I, _F3, 0x0003),
    "lh": (_I, _F3, 0x1003),
    "lw": (_I, _F3, 0x2003),
    "lbu": (_I, _F3, 0x4003),
    "lhu": (_I, _F3, 0x5003),
    "sb": (_S, _F3, 0x0023),
    "sh": (_S, _F3, 0x1023),
    "sw": (_S, _F3, 0x2023),
    "addi": (_I, _F3, 0x0013),
    "slti": (_I, _F3, 0x2013),
    "sltiu": (_I, _F3, 0x3013),
    "xori": (_I, _F3, 0x4013),
    "ori": (_I, _F3, 0x6013),
    "andi": (_I, _F3, 0x7013),
    "slli": (_I, _F7_F3, 0x0000_1013),
    "srli": (_I, _F7_F3, 0x0000_5013),
    "srai": (_I, _F7_F3, 0x4000_5013),
    "add": (_R, _F7_F3, 0x0000_0033),
    "sub": (_R, _F7_F3, 0x4000_0033),
    "sll": (_R, _F7_F3, 0x0000_1033),
    "slt": (_R, _F7_F3, 0x0000_2033),
    "sltu": (_R, _F7_F3, 0x0000_3033),
    "xor": (_R, _F7_F3, 0x0000_4033),
    "srl": (_R, _F7_F3, 0x0000_5033),
    "sra": (_R, _F7_F3, 0x4000_5033),
    "or": (_R, _F7_F3, 0x0000_6033),
    "and": (_R, _F7_F3, 0x0000_7033),
    # rd, rs1, fm, pred and succ are reserved fields that base implementations ignore.
    "fence": (None, _F3, 0x000F),
    "ecall": (None, MASK32, 0x0000_0073),
    "ebreak": (None, MASK32, 0x0010_0073),
}
LOADS = {"lb", "lh", "lw", "lbu", "lhu"}
STORES = {"sb", "sh", "sw"}
BRANCHES = {"beq", "bne", "blt", "bge", "bltu", "bgeu"}


def decode(word):
    """Name of the instruction, or None if the word is not legal RV32I."""
    names = [n for n, (_, mask, match) in INSTRUCTIONS.items() if word & mask == match]
    assert len(names) <= 1, f"{word:#010x} matches {names}"
    return names[0] if names else None


def bits(word, high, low):
    return (word >> low) & ((1 << (high - low + 1)) - 1)


def signed(value, width=32):
    value &= (1 << width) - 1
    return value - (1 << width) if value >> (width - 1) else value


def immediate(word, fmt):
    """Spec section "Immediate Encoding Variants", as an unsigned 32-bit value."""
    if fmt == "I":
        value = signed(bits(word, 31, 20), 12)
    elif fmt == "S":
        value = signed(bits(word, 31, 25) << 5 | bits(word, 11, 7), 12)
    elif fmt == "B":
        value = signed(
            bits(word, 31, 31) << 12 | bits(word, 7, 7) << 11 | bits(word, 30, 25) << 5 | bits(word, 11, 8) << 1, 13
        )
    elif fmt == "U":
        value = bits(word, 31, 12) << 12
    else:
        assert fmt == "J"
        value = signed(
            bits(word, 31, 31) << 20 | bits(word, 19, 12) << 12 | bits(word, 20, 20) << 11 | bits(word, 30, 21) << 1,
            21,
        )
    return value & MASK32
