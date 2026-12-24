import random

import pytest

from asm import assemble
from disasm import disassemble
from model.isa import INSTRUCTIONS, MASK32


def test_output_assembles_back_to_the_same_word():
    rng = random.Random(1)
    for name, (fmt, mask, match) in INSTRUCTIONS.items():
        if fmt in ("B", "J", None):
            continue
        for _ in range(50):
            word = match | rng.getrandbits(32) & ~mask & MASK32
            assert assemble(disassemble(word, 0)) == [word]


@pytest.mark.parametrize(
    "word, pc, text",
    [
        (0xFE05_0EE3, 4, "beq a0, zero, 0x0"),
        (0x0040_00EF, 0x10, "jal ra, 0x14"),
        (0x0000_0073, 0, "ecall"),
        (0xFFFF_FFFF, 0, ".word 0xffffffff"),
    ],
)
def test_targets_are_absolute_and_illegal_words_are_shown(word, pc, text):
    assert disassemble(word, pc) == text
