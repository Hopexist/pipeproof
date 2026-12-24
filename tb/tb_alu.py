import cocotb

from model.isa import CORNERS, MASK32, signed
from lib.stimulus import check, seeded_rng, settle

# {funct7[5], funct3}: spec section "Integer Computational Instructions".
OPERATIONS = {
    0b0000: ("add", lambda a, b: a + b),
    0b1000: ("sub", lambda a, b: a - b),
    0b0001: ("sll", lambda a, b: a << (b & 31)),
    0b0010: ("slt", lambda a, b: signed(a) < signed(b)),
    0b0011: ("sltu", lambda a, b: a < b),
    0b0100: ("xor", lambda a, b: a ^ b),
    0b0101: ("srl", lambda a, b: a >> (b & 31)),
    0b1101: ("sra", lambda a, b: signed(a) >> (b & 31)),
    0b0110: ("or", lambda a, b: a | b),
    0b0111: ("and", lambda a, b: a & b),
}


async def check_op(dut, op, a, b):
    name, reference = OPERATIONS[op]
    await settle(dut, op=op, a=a, b=b)
    check(dut, f"{name} a={a:#010x} b={b:#010x}", result=int(reference(a, b)) & MASK32)


@cocotb.test()
async def corners_crossed(dut):
    values = [*CORNERS, 31, 32]  # 32 shows that shifts use only the low 5 bits
    for op in OPERATIONS:
        for a in values:
            for b in values:
                await check_op(dut, op, a, b)


@cocotb.test()
async def random_operands(dut):
    rng = seeded_rng()
    for op in OPERATIONS:
        for _ in range(500):
            await check_op(dut, op, rng.getrandbits(32), rng.getrandbits(32))


@cocotb.test()
async def unused_op_codes_give_zero(dut):
    for op in set(range(16)) - set(OPERATIONS):
        await settle(dut, op=op, a=MASK32, b=MASK32)
        check(dut, f"op={op}", result=0)
