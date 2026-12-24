"""Compares a core with the golden model, cycle by cycle. Knows nothing about the simulator.

Cycle 1 is the cycle in which the core fetches its first instruction after reset.
"""

from collections import deque
from dataclasses import fields

from asm import ABI_NAMES
from disasm import disassemble
from model.isa import BRANCHES, INSTRUCTIONS, LOADS, bits, decode
from model.rv32i import CONDITIONS, Retire, Rv32i

FIRST_RETIRE = 5  # IF, ID, EX, MEM, WB
PATIENCE = 10  # the longest legal gap between two retirements is 3 cycles


class Mismatch(AssertionError):
    pass


def sources(insn):
    fmt = INSTRUCTIONS[decode(insn)][0] if decode(insn) else None
    used = {"R": 2, "S": 2, "B": 2, "I": 1}.get(fmt, 0)
    return {bits(insn, 19, 15), bits(insn, 24, 20)} if used == 2 else {bits(insn, 19, 15)} if used else set()


def show(record):
    return " ".join(f"{f.name}={int(getattr(record, f.name)):#x}" for f in fields(record))


class Scoreboard:
    def __init__(self, program, data=None):
        self.model = Rv32i(program, data)
        self.history = deque(maxlen=8)
        self.done = False
        self.retired = 0
        self.cycles = 0  # up to and including the last retirement
        self._due = FIRST_RETIRE
        self._load_rd = 0  # register loaded by the previous instruction
        self._access = None

    def fail(self, cycle, reason):
        lines = [f"cycle {cycle}: {reason}", "last retired instructions:"]
        lines += [f"  cycle {c}: {r.pc:#010x}: {disassemble(r.insn, r.pc)}" for c, r in self.history]
        raise Mismatch("\n".join(lines) + "\n")

    def step(self, cycle, record, access):
        """Check one cycle.

        record: the Retire record, or None if nothing retired.
        access: (address, read mask, write mask, write data) on the memory bus, or None.
        """
        if record:
            self._check_record(cycle, record)
        elif not self.done and cycle >= self._due + PATIENCE:
            self.fail(cycle, f"no instruction retired for {PATIENCE} cycles after it was due")
        # An instruction uses the bus in MEM, one cycle before it retires.
        uses_bus = record and record.mem_rmask | record.mem_wmask
        expected = (record.mem_addr, record.mem_rmask, record.mem_wmask, record.mem_wdata) if uses_bus else None
        if self._access != expected:
            self.fail(cycle, f"the memory bus showed {self._access} last cycle, but {expected} retired")
        self._access = access

    def _check_record(self, cycle, actual):
        if self.done:
            self.fail(cycle, f"an instruction retired after the core halted: {show(actual)}")
        rs1, rs2 = (self.model.regs[bits(self.model.fetch(), low + 4, low)] for low in (15, 20))
        expected = self.model.step()
        if actual != expected:
            wrong = [f.name for f in fields(Retire) if getattr(actual, f.name) != getattr(expected, f.name)]
            self.fail(
                cycle,
                f"wrong {', '.join(wrong)}\n"
                f"  expected {show(expected)}  # {disassemble(expected.insn, expected.pc)}\n"
                f"  actual   {show(actual)}  # {disassemble(actual.insn, actual.pc)}",
            )
        name = decode(expected.insn)
        stall = self._load_rd != 0 and self._load_rd in sources(expected.insn)
        if cycle != self._due + stall:
            self.fail(
                cycle,
                f"wrong timing: {disassemble(expected.insn, expected.pc)} was due in cycle {self._due + stall}",
            )
        # Not "next_pc != pc + 4": a branch taken to the next instruction still costs a flush.
        redirects = name in ("jal", "jalr") or (name in BRANCHES and CONDITIONS[name](rs1, rs2))
        self._due = cycle + (3 if redirects else 1)
        self._load_rd = expected.rd_addr if name in LOADS else 0
        self.history.append((cycle, expected))
        self.retired += 1
        self.cycles = cycle
        self.done = expected.trap

    def finish(self, regs, dmem):
        """Check the state the core really holds, not only what it reported."""
        if not self.done:
            self.fail(self.cycles, "the core stopped before the program ended")
        for name, actual, expected in zip(ABI_NAMES.split(), regs, self.model.regs, strict=True):
            if actual != expected:
                self.fail(self.cycles, f"register {name} holds {actual:#x}, expected {expected:#x}")
        for address in sorted(dmem.keys() | self.model.dmem.keys()):
            actual, expected = dmem.get(address, 0), self.model.dmem.get(address, 0)
            if actual != expected:
                self.fail(self.cycles, f"memory byte {address:#x} holds {actual:#x}, expected {expected:#x}")
