import random

import pytest

from asm import AsmError, assemble
from model.isa import INSTRUCTIONS, decode, immediate


@pytest.mark.parametrize(
    "source, words",
    [
        ("nop", [0x0000_0013]),
        ("ret", [0x0000_8067]),
        ("ecall\nebreak", [0x0000_0073, 0x0010_0073]),
        ("fence", [0x0FF0_000F]),
        ("mv a0, a1", [0x0005_8513]),
        ("add x1, x2, x3", [0x0031_00B3]),
        ("lw a0, -4(sp)", [0xFFC1_2503]),
        ("sw a0, 8(sp)", [0x00A1_2423]),
        ("srai a0, a0, 3", [0x4035_5513]),
        ("lui t0, 0x12345", [0x1234_52B7]),
        ("x: j x", [0x0000_006F]),
        ("x: nop\nbeqz a0, x", [0x0000_0013, 0xFE05_0EE3]),
        ("jal x\nx: .word 0xdeadbeef  # data", [0x0040_00EF, 0xDEAD_BEEF]),
        ("li a0, -1", [0xFFF0_0513]),
        ("li a0, 0x1000", [0x0000_1537]),
        ("li a0, 0xfff", [0x0000_1537, 0xFFF5_0513]),
    ],
)
def test_known_encodings(source, words):
    assert assemble(source) == words


def test_random_operands_round_trip():
    rng = random.Random(1)
    for name, (fmt, _, _) in INSTRUCTIONS.items():
        if fmt not in ("B", "J"):
            continue
        for _ in range(50):
            gap = rng.randrange(1000)
            operands = "x1, x2, target" if fmt == "B" else "x1, target"
            forward = assemble(f"{name} {operands}\n" + "nop\n" * gap + "target: nop")
            assert decode(forward[0]) == name and immediate(forward[0], fmt) == 4 * (gap + 1)
            backward = assemble("target: nop\n" + "nop\n" * gap + f"{name} {operands}")
            assert decode(backward[-1]) == name and immediate(backward[-1], fmt) == -4 * (gap + 1) & 0xFFFF_FFFF


@pytest.mark.parametrize(
    "source",
    [
        "frob a0, a1",
        "add a0, a1",
        "add a0, a1, q7",
        "addi a0, a0, 2048",
        "slli a0, a0, 32",
        "lui a0, 0x100000",
        "li a0, 0x100000000",
        "lw a0, a1",
        "j nowhere",
        "x: nop\nx: nop",
        "beq a0, a1, x\n" + "nop\n" * 1024 + "x: nop",
    ],
)
def test_bad_source_is_rejected_with_its_line(source):
    with pytest.raises(AsmError, match=r"line \d+"):
        assemble(source)
