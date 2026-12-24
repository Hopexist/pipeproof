import cocotb

from lib.stimulus import check, seeded_rng, settle

REGFILE, FROM_MEM, FROM_WB = 0, 1, 2
FLAGS = ("id_valid", "ex_valid", "ex_is_load", "ex_redirect", "mem_valid", "mem_trap", "wb_valid")
REGISTERS = ("id_rs1", "id_rs2", "ex_rs1", "ex_rs2", "ex_rd", "mem_rd", "wb_rd")


def expected_outputs(s):
    def source(rs):
        """The youngest older instruction that writes rs supplies the operand."""
        for valid, rd, code in ((s["mem_valid"], s["mem_rd"], FROM_MEM), (s["wb_valid"], s["wb_rd"], FROM_WB)):
            if valid and rd == rs != 0:
                return code
        return REGFILE

    trap = s["mem_valid"] and s["mem_trap"]
    redirect = s["ex_valid"] and s["ex_redirect"]
    load_use = (
        s["id_valid"] and s["ex_valid"] and s["ex_is_load"]
        and s["ex_rd"] != 0 and s["ex_rd"] in (s["id_rs1"], s["id_rs2"])
    )  # fmt: skip
    return {
        "ex_fwd_rs1": source(s["ex_rs1"]),
        "ex_fwd_rs2": source(s["ex_rs2"]),
        # A flushed instruction must not also hold the PC, or the redirect would be lost.
        "stall_if_id": bool(load_use and not redirect and not trap),
        "flush_id": bool(redirect or trap),
        "flush_ex": bool(redirect or trap or load_use),
        "flush_mem": bool(trap),
    }


async def check_state(dut, **overrides):
    state = dict.fromkeys(FLAGS + REGISTERS, 0) | overrides
    await settle(dut, **state)
    check(dut, f"{ {k: v for k, v in state.items() if v} }", **expected_outputs(state))


@cocotb.test()
async def every_flag_with_matching_registers(dut):
    for flags in range(1 << len(FLAGS)):
        state = {name: flags >> i & 1 for i, name in enumerate(FLAGS)}
        for rd in (0, 5, 31):
            for match in range(1 << 4):
                rs = {name: rd if match >> i & 1 else 9 for i, name in enumerate(REGISTERS[:4])}
                await check_state(dut, **state, **rs, ex_rd=rd, mem_rd=rd, wb_rd=rd)


@cocotb.test()
async def random_states(dut):
    rng = seeded_rng()
    for _ in range(20000):
        pool = [0, *(rng.randrange(32) for _ in range(3))]
        state = {name: rng.getrandbits(1) for name in FLAGS} | {name: rng.choice(pool) for name in REGISTERS}
        await check_state(dut, **state)
