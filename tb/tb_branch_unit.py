import cocotb

from model.isa import CORNERS, MASK32, signed
from lib.stimulus import check, seeded_rng, settle

CONDITIONS = {
    0b000: ("beq", lambda a, b: a == b),
    0b001: ("bne", lambda a, b: a != b),
    0b100: ("blt", lambda a, b: signed(a) < signed(b)),
    0b101: ("bge", lambda a, b: signed(a) >= signed(b)),
    0b110: ("bltu", lambda a, b: a < b),
    0b111: ("bgeu", lambda a, b: a >= b),
}


async def drive(dut, kind=None, op=0, rs1=0, rs2=0, pc=0, imm=0):
    flags = {f"is_{k}": k == kind for k in ("branch", "jal", "jalr")}
    await settle(dut, **flags, op=op, rs1=rs1, rs2=rs2, pc=pc, imm=imm)


def random_pc_imm(rng):
    # Even offsets, as B and J immediates are; half of them are not 4-byte aligned.
    return rng.getrandbits(30) << 2, (signed(rng.getrandbits(13), 13) & ~1) & MASK32


@cocotb.test()
async def branch_conditions(dut):
    rng = seeded_rng()
    pairs = [(a, b) for a in CORNERS for b in CORNERS]
    pairs += [(rng.getrandbits(32), rng.getrandbits(32)) for _ in range(300)]
    pairs += [(a, a) for a, _ in pairs[-20:]]
    for op, (name, reference) in CONDITIONS.items():
        for a, b in pairs:
            pc, imm = random_pc_imm(rng)
            await drive(dut, "branch", op, a, b, pc, imm)
            taken, target = reference(a, b), (pc + imm) & MASK32
            context = f"{name} rs1={a:#x} rs2={b:#x} pc={pc:#x} imm={imm:#x}"
            # Spec: a misaligned target only raises an exception when the branch is taken.
            check(dut, context, redirect=taken, misaligned=taken and target % 4 != 0)
            if taken:
                check(dut, context, target=target)


@cocotb.test()
async def jumps(dut):
    rng = seeded_rng()
    for _ in range(1000):
        pc, imm = random_pc_imm(rng)
        await drive(dut, "jal", rng.randrange(8), rng.getrandbits(32), rng.getrandbits(32), pc, imm)
        target = (pc + imm) & MASK32
        check(dut, f"jal pc={pc:#x} imm={imm:#x}", redirect=1, target=target, misaligned=target % 4 != 0)

        rs1, imm = rng.getrandbits(32), signed(rng.getrandbits(12), 12) & MASK32
        await drive(dut, "jalr", 0, rs1, rng.getrandbits(32), pc, imm)
        target = (rs1 + imm) & MASK32 & ~1
        check(dut, f"jalr rs1={rs1:#x} imm={imm:#x}", redirect=1, target=target, misaligned=target % 4 != 0)


@cocotb.test()
async def other_instructions_never_redirect(dut):
    rng = seeded_rng()
    for _ in range(200):
        a = rng.getrandbits(32)
        await drive(dut, None, rng.randrange(8), a, a, rng.getrandbits(32), rng.getrandbits(32))
        check(dut, "no control transfer", redirect=0, misaligned=0)
    for op in (0b010, 0b011):  # not branch encodings; the decoder rejects them
        await drive(dut, "branch", op, 1, 1)
        check(dut, f"op={op}", redirect=0, misaligned=0)
