"""Each check in the scoreboard must be seen to fire. No simulator needed."""

from dataclasses import fields, replace

import pytest

from asm import assemble
from lib.scoreboard import FIRST_RETIRE, Mismatch, Scoreboard
from model.rv32i import Retire, Rv32i

PROGRAM = """
    li   s0, 0x10000
    li   t0, 0xab
    sw   t0, 4(s0)
    lw   a0, 4(s0)
    addi a1, a0, 1
    beq  a0, a0, next
    li   a1, 0
next:
    lbu  a2, 4(s0)
    ecall
"""
# One cycle each, plus one after LW (load-use) and two after the taken BEQ.
CYCLES = [5, 6, 7, 8, 10, 11, 14, 15]


def access_of(record):
    if not record.mem_rmask | record.mem_wmask:
        return None
    return record.mem_addr, record.mem_rmask, record.mem_wmask, record.mem_wdata


def play(source=PROGRAM, cycles=CYCLES, edit=None, bus=None, drain=3, finish=True):
    """Feed the scoreboard what a correct core would show, with optional corruption."""
    model = Rv32i(assemble(source))
    records = dict(zip(cycles, model.run(100), strict=True))
    accesses = {cycle - 1: access_of(record) for cycle, record in records.items() if access_of(record)}
    edit and edit(records)
    bus and bus(accesses)
    board = Scoreboard(assemble(source))
    for cycle in range(1, cycles[-1] + drain + 1):
        board.step(cycle, records.get(cycle), accesses.get(cycle))
    if finish:
        board.finish(model.regs, model.dmem)
    return board


def test_a_correct_core_passes():
    board = play()
    assert board.done and (board.retired, board.cycles) == (8, 15)
    assert CYCLES[0] == FIRST_RETIRE


@pytest.mark.parametrize("field", [f.name for f in fields(Retire)])
def test_every_retire_field_is_compared(field):
    def corrupt(records):
        records[8] = replace(records[8], **{field: getattr(records[8], field) ^ 1})

    with pytest.raises(Mismatch, match=rf"(?s)cycle 8.*{field}"):
        play(edit=corrupt)


def test_mismatch_report_shows_both_records_history_and_disassembly():
    source = "\n".join(f"addi a0, a0, {i}" for i in range(12)) + "\necall"

    def corrupt(records):
        records[15] = replace(records[15], rd_wdata=0x99)

    with pytest.raises(Mismatch) as error:
        play(source, list(range(5, 18)), edit=corrupt)
    report = str(error.value)
    assert "cycle 15" in report
    assert "0x99" in report and "0x37" in report
    assert "addi a0, a0, 10" in report
    assert [f"addi a0, a0, {i}\n" in report for i in range(1, 10)] == [False] + [True] * 8


@pytest.mark.parametrize(
    "cycles",
    [
        [6, 7, 8, 9, 11, 12, 15, 16],  # first instruction late
        [5, 6, 7, 8, 9, 10, 13, 14],  # no load-use stall
        [5, 6, 7, 8, 10, 11, 13, 14],  # one flushed slot instead of two
        [5, 6, 7, 8, 10, 11, 14, 16],  # a stall for no reason
    ],
)
def test_wrong_timing_is_reported(cycles):
    with pytest.raises(Mismatch, match="timing"):
        play(cycles=cycles)


def test_a_load_to_x0_never_stalls():
    play("lw zero, 0(zero)\nadd a0, zero, zero\necall", [5, 6, 7])


def test_a_silent_core_is_reported():
    board = Scoreboard(assemble(PROGRAM))
    with pytest.raises(Mismatch, match="no instruction retired"):
        for cycle in range(1, 100):
            board.step(cycle, None, None)


def test_stopping_before_the_trap_is_reported():
    board = Scoreboard(assemble(PROGRAM))
    with pytest.raises(Mismatch, match="before the program ended"):
        board.finish([0] * 32, {})


def test_retiring_after_the_halt_is_reported():
    def corrupt(records):
        records[16] = replace(records[15], order=8)

    with pytest.raises(Mismatch, match="after the core halted"):
        play(edit=corrupt)


@pytest.mark.parametrize(
    "bus",
    [
        lambda a: a.pop(6),  # the store never reached memory
        lambda a: a.update({6: (0x10004, 0, 0b1111, 0xAC)}),  # wrong data on the bus
        lambda a: a.update({12: (0x10008, 0, 0b1111, 1)}),  # a flushed store reached memory
        lambda a: a.update({15: (0x10008, 0, 0b1111, 1)}),  # a store younger than the trap
        lambda a: a.update({17: (0x10008, 0b1111, 0, 0)}),  # a load after the halt
    ],
)
def test_the_memory_bus_must_match_what_retires(bus):
    with pytest.raises(Mismatch, match="memory bus"):
        play(bus=bus)


def test_final_registers_and_memory_are_compared():
    board = play(finish=False)
    regs, dmem = board.model.regs, board.model.dmem
    board.finish(regs, dmem)
    with pytest.raises(Mismatch, match="a1"):
        board.finish([*regs[:11], regs[11] + 1, *regs[12:]], dmem)
    with pytest.raises(Mismatch, match="0x10004"):
        board.finish(regs, dmem | {0x10004: 0})
    with pytest.raises(Mismatch, match="0x20000"):
        board.finish(regs, dmem | {0x20000: 1})
