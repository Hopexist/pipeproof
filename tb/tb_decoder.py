import cocotb

from model.isa import BRANCHES, INSTRUCTIONS, LOADS, MASK32, STORES, bits, decode
from lib.stimulus import check, seeded_rng, settle

IMM_CODES = {"I": 0, "S": 1, "B": 2, "U": 3, "J": 4}
RS1, PC, ZERO = 0, 1, 2
ALU_CODES = {
    "add": 0b0000, "sub": 0b1000, "sll": 0b0001, "slt": 0b0010, "sltu": 0b0011,
    "xor": 0b0100, "srl": 0b0101, "sra": 0b1101, "or": 0b0110, "and": 0b0111,
}  # fmt: skip
IMMEDIATE_FORM = {
    "addi": "add", "slti": "slt", "sltiu": "sltu", "xori": "xor", "ori": "or",
    "andi": "and", "slli": "sll", "srli": "srl", "srai": "sra",
}  # fmt: skip


def expected_outputs(word):
    name = decode(word)
    fmt = INSTRUCTIONS[name][0] if name else None
    out = {
        "rd_addr": bits(word, 11, 7) if fmt and fmt in "RIUJ" else 0,
        "rs1_addr": bits(word, 19, 15) if fmt and fmt in "RISB" else 0,
        "rs2_addr": bits(word, 24, 20) if fmt and fmt in "RSB" else 0,
        "is_load": name in LOADS,
        "is_store": name in STORES,
        "is_branch": name in BRANCHES,
        "is_jal": name == "jal",
        "is_jalr": name == "jalr",
        "is_env": name in ("ecall", "ebreak"),
        "illegal": name is None,
    }
    if fmt in IMM_CODES:
        out["imm_type"] = IMM_CODES[fmt]
    # The ALU computes results and data addresses; branch_unit handles jumps and branches.
    operation = IMMEDIATE_FORM.get(name, name if fmt == "R" else None)
    if name in LOADS | STORES | {"lui", "auipc"}:
        operation = "add"
    if operation:
        out["alu_op"] = ALU_CODES[operation]
        out["alu_a_sel"] = {"lui": ZERO, "auipc": PC}.get(name, RS1)
        out["alu_b_imm"] = fmt != "R"
    return out


async def check_word(dut, word):
    await settle(dut, insn=word)
    check(dut, f"insn={word:#010x} ({decode(word)})", **expected_outputs(word))


@cocotb.test()
async def every_legal_instruction(dut):
    rng = seeded_rng()
    for _, mask, match in INSTRUCTIONS.values():
        for _ in range(200):
            await check_word(dut, match | rng.getrandbits(32) & ~mask & MASK32)


@cocotb.test()
async def one_bit_away_from_legal(dut):
    rng = seeded_rng()
    for _, mask, match in INSTRUCTIONS.values():
        for _ in range(5):
            word = match | rng.getrandbits(32) & ~mask & MASK32
            for bit in range(32):
                await check_word(dut, word ^ 1 << bit)


@cocotb.test()
async def every_opcode_funct3_funct7(dut):
    for selector in range(1 << 17):
        word = bits(selector, 16, 10) << 25 | bits(selector, 9, 7) << 12 | bits(selector, 6, 0)
        if word & 3 == 3 or selector % 128 < 4:  # sample the 16-bit encodings, which are all illegal
            await check_word(dut, word)


@cocotb.test()
async def random_words(dut):
    rng = seeded_rng()
    for _ in range(5000):
        await check_word(dut, rng.getrandbits(32))
