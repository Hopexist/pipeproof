import re
from pathlib import Path

import pytest

from asm import REGISTERS, assemble
from model.isa import INSTRUCTIONS, decode
from model.rv32i import Rv32i

PROGRAMS = sorted((Path(__file__).resolve().parent.parent / "programs").glob("*.s"))


def run(source, limit=10_000):
    cpu = Rv32i(assemble(source))
    return cpu, list(cpu.run(limit))


def state_of(cpu, name):
    """A register, or the memory word at an address such as 0x10000."""
    if name in REGISTERS:
        return cpu.regs[REGISTERS[name]]
    return sum(cpu.dmem.get(int(name, 0) + i, 0) << 8 * i for i in range(4))


@pytest.mark.parametrize("path", PROGRAMS, ids=lambda p: p.stem)
def test_directed_program(path):
    source = path.read_text()
    expected = dict(item.split("=") for item in re.search(r"# expect: (.*)", source)[1].split())
    cause = expected.pop("cause", "ecall")
    cpu, trace = run(source)
    assert cpu.halted and trace[-1].trap
    assert (decode(trace[-1].insn) or "illegal") == cause
    actual = {name: hex(state_of(cpu, name)) for name in expected}
    assert actual == {name: hex(int(value, 0)) for name, value in expected.items()}


def test_programs_retire_every_instruction():
    retired = {decode(r.insn) for path in PROGRAMS for r in run(path.read_text())[1]}
    assert set(INSTRUCTIONS) <= retired


def test_order_and_pc_form_a_chain():
    _, trace = run("li a0, 3\nx: addi a0, a0, -1\nbne a0, zero, x\necall")
    assert [r.order for r in trace] == list(range(len(trace)))
    assert trace[0].pc == 0
    assert all(a.next_pc == b.pc for a, b in zip(trace, trace[1:]))


def test_writes_to_x0_are_reported_as_no_write():
    cpu, trace = run("addi x0, x0, 7\necall")
    assert (trace[0].rd_addr, trace[0].rd_wdata, cpu.regs[0]) == (0, 0, 0)


def test_store_and_load_records_use_word_address_and_lanes():
    _, trace = run("li s0, 0x10000\nli t0, 0xab\nsb t0, 3(s0)\nlhu a0, 2(s0)\necall")
    store, load = trace[-3], trace[-2]
    assert (store.mem_addr, store.mem_wmask, store.mem_wdata, store.mem_rmask) == (0x10000, 0b1000, 0xAB00_0000, 0)
    assert (load.mem_addr, load.mem_rmask, load.mem_rdata, load.mem_wmask) == (0x10000, 0b1100, 0xAB00_0000, 0)
    assert (load.rd_addr, load.rd_wdata) == (10, 0xAB00)


def test_a_trap_has_no_side_effects_and_halts():
    cpu, trace = run("li t0, 0x10001\nsw t0, 0(t0)\nnop")
    last = trace[-1]
    assert last.trap and cpu.halted
    assert (last.rd_addr, last.mem_rmask, last.mem_wmask) == (0, 0, 0)
    assert cpu.dmem == {}
    with pytest.raises(RuntimeError):
        cpu.step()


def test_untaken_branch_to_a_misaligned_target_does_not_trap():
    beq_plus_2 = 0x0000_0163  # beq x0, x0, +2
    bne_plus_2 = 0x0000_1163  # bne x0, x0, +2
    assert not Rv32i([bne_plus_2]).step().trap
    assert Rv32i([beq_plus_2]).step().trap


def test_running_off_the_program_is_an_illegal_instruction():
    _, trace = run("nop")
    assert (len(trace), trace[-1].insn, trace[-1].trap) == (2, 0, True)
