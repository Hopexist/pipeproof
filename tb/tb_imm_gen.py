import cocotb

from model.isa import CORNERS, immediate
from lib.stimulus import check, seeded_rng, settle

FORMATS = "ISBUJ"  # order of imm_type_e


@cocotb.test()
async def every_format(dut):
    rng = seeded_rng()
    words = CORNERS + [1 << i for i in range(32)] + [rng.getrandbits(32) for _ in range(1000)]
    for code, fmt in enumerate(FORMATS):
        for word in words:
            await settle(dut, insn=word >> 7, imm_type=code)
            check(dut, f"{fmt} insn={word:#010x}", imm=immediate(word, fmt))


@cocotb.test()
async def unused_type_codes_give_zero(dut):
    for code in range(len(FORMATS), 8):
        await settle(dut, insn=(1 << 25) - 1, imm_type=code)
        check(dut, f"imm_type={code}", imm=0)
