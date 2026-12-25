"""The collector must count what happened, and nothing else. No simulator needed."""

import pytest

from asm import assemble
from lib.coverage import ALL_BINS, EXCLUDED, REQUIRED, Collector, Pipe, reason_excluded
from model.isa import bits
from model.rv32i import Rv32i

EMPTY = Pipe(*[0] * 18)


def collect(source, edit=None):
    """Retire each instruction alone, five cycles apart, after showing it in EX."""
    collector, model = Collector(), Rv32i(assemble(source))
    for index, record in enumerate(model.run(100)):
        cycle = 10 + 5 * index
        pipe = {"ex_valid": 1, "ex_pc": record.pc, "ex_insn": record.insn}
        if bits(record.insn, 6, 0) == 0x63:
            pipe["ex_taken"] = int(record.next_pc != record.pc + 4)
        stages = {cycle - 2: pipe}
        edit and edit(index, stages, cycle)
        for c in range(cycle - 4, cycle):
            collector.step(c, None, Pipe(**{**EMPTY.__dict__, **stages.get(c, {})}))
        collector.step(cycle, record, EMPTY)
    return collector.hits


def group(hits, name):
    return {bin_[len(name) + 1 :] for bin_ in hits if bin_.startswith(name + " ")}


def test_every_exclusion_matches_a_bin_and_has_a_reason():
    for pattern, reason in EXCLUDED.items():
        assert reason and any(reason_excluded(b) == reason for b in ALL_BINS), pattern
    assert len(set(ALL_BINS)) == len(ALL_BINS)


def test_distance_counts_retired_instructions():
    hits = collect("li a0, 4\n lui a1, 1\n add a2, a0, a1\n sw a0, 0(a0)\n beq a2, a2, e\n nop\n e: jal a3, n\n n: jalr a4, 4(a3)\n ecall")
    assert group(hits, "dependency") == {
        "alu -> alu rs1 distance 2",
        "upper -> alu rs2 distance 1",
        "alu -> store both distance 3",
        "alu -> branch both distance 2",
        "link -> jalr rs1 distance 1",
    }


def test_only_the_latest_writer_counts_and_x0_never_does():
    hits = collect("lui a0, 1\n li a0, 1\n li x0, 5\n add a1, a0, x0\n ecall")
    assert group(hits, "dependency") == {"alu -> alu rs1 distance 2"}


def test_a_register_field_that_is_not_an_operand_does_not_count():
    # The immediate 10 sits where rs2 would be, and a0 is x10.
    assert group(collect("lui a0, 1\n addi a1, x0, 10\n ecall"), "dependency") == set()


def test_a_flushed_instruction_counts_for_nothing():
    def flushed(index, stages, cycle):
        if index == 0:  # a SUB in EX that never retires
            stages[cycle - 1] = {"ex_valid": 1, "ex_pc": 0x40, "ex_insn": assemble("sub a0, a1, a2")[0]}

    assert collect("nop\n ecall", flushed) == collect("nop\n ecall")


def test_a_branch_flushed_in_id_counts_only_as_that():
    def flushed(index, stages, cycle):
        if index == 0:
            stages[cycle - 2] |= {"ex_redirect": 1, "id_valid": 1, "id_insn": assemble("x: bne a0, a1, x")[0]}

    extra = collect("nop\n ecall", flushed) - collect("nop\n ecall")
    assert set(extra) == {"interaction branch in a flushed slot"}


def test_a_trapping_instruction_only_counts_if_it_is_ecall_or_ebreak():
    assert set(collect("lw a0, 2(x0)")) == set()
    assert set(collect("ebreak")) == {"instruction ebreak"}


def test_retiring_an_instruction_that_was_not_in_ex_is_an_error():
    with pytest.raises(AssertionError, match="was not in EX two cycles ago"):
        collect("nop\n ecall", lambda index, stages, cycle: stages.clear())


def test_forwarding_source_and_its_producer():
    def edit(index, stages, cycle):
        if index == 0:
            stages[cycle - 2] |= {
                "ex_fwd_rs1": 1, "ex_fwd_rs2": 2, "mem_valid": 1, "wb_valid": 1, "mem_rd": 10, "wb_rd": 10,
                "mem_insn": assemble("lui a0, 1")[0], "wb_insn": assemble("lw a0, 0(x0)")[0],
            }  # fmt: skip

    assert group(collect("add a1, a0, a2\n ecall", edit), "forwarding") == {
        "rs1 from ex_mem, upper",
        "rs1 with ex_mem and mem_wb both matching",
        "rs2 from mem_wb, load",
    }


def test_hitting_an_excluded_bin_fails():
    def edit(index, stages, cycle):
        stages[cycle - 2] |= {"ex_fwd_rs1": 1, "mem_insn": assemble("lw a0, 0(x0)")[0]}

    with pytest.raises(AssertionError, match="excluded as impossible"):
        collect("addi a1, a0, 1\n ecall", edit)


def test_branches_by_direction_and_outcome():
    hits = collect("li a0, 1\n top: addi a0, a0, -1\n beqz a0, top\n beq x0, a0, on\n nop\n on: bne x0, x0, on2\n on2: ecall")
    assert group(hits, "control") == {
        "beq taken backward", "beq not taken backward", "beq not taken forward", "bne not taken forward",
    }  # fmt: skip


def test_a_stalled_branch():
    def edit(index, stages, cycle):
        if index == 1:
            stages[cycle - 4] = {"stall_if_id": 1}

    source = "lw a0, 0(x0)\n beqz a0, on\n on: ecall"
    assert group(collect(source, edit), "interaction") == {"load-use stall feeding a branch"}
    assert group(collect(source), "interaction") == set()


def test_store_after_load():
    same = "store right after a load of the same address"
    assert group(collect("lw a0, 0(x0)\n sb a1, 3(x0)\n ecall"), "interaction") == {same}
    assert group(collect("lb a0, 0(x0)\n sb a1, 3(x0)\n ecall"), "interaction") == set()
    assert group(collect("lw a0, 0(x0)\n nop\n sw a1, 0(x0)\n ecall"), "interaction") == set()


def test_load_data_corners():
    hits = collect("li a0, 0x8000\n sh a0, 2(x0)\n lh a1, 2(x0)\n lbu a1, 2(x0)\n lb a1, 3(x0)\n ecall")
    assert {h for h in group(hits, "data") if h.startswith("l")} == {
        "lh offset 2 sign bit 1", "lbu offset 2 sign bit 0", "lb offset 3 sign bit 1",
    }  # fmt: skip


def test_alu_data_corners():
    def edit(index, stages, cycle):
        stages[cycle - 2] |= {"ex_alu_a": 0x8000_0000, "ex_alu_b": 0xFFFF_FFFF}

    assert group(collect("sra a0, a1, a2\n slti a0, a1, -1\n ecall", edit), "data") == {
        "sra a=negative b=31",
        "slt a=negative b=negative",
    }


def test_far_and_misaligned_control_transfers():
    def b(match, offset):
        return f".word {match | (offset >> 11 & 1) << 7 | (offset >> 1 & 15) << 8 | (offset >> 5 & 63) << 25 | (offset >> 12 & 1) << 31:#x}"

    bins = {"branch not taken, misaligned target", "branch taken over more than 2 KiB", "jal over more than 512 KiB"}
    bne, beq = 0x1063, 0x0063  # of x0 and x0
    assert bins & group(collect(b(bne, 6)), "control") == {"branch not taken, misaligned target"}
    assert bins & group(collect(b(bne, 2048)), "control") == set()
    assert bins & group(collect(b(beq, 2048)), "control") == {"branch taken over more than 2 KiB"}
    assert bins & group(collect(b(beq, 2046)), "control") == set()  # misaligned, so it traps
    assert bins & group(collect(".word 0x8000006f"), "control") == {"jal over more than 512 KiB"}
