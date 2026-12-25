"""Functional coverage: which interesting situations the CPU really went through.

Everything is counted from the retire port and from signals inside the pipeline, never from
what a program was meant to do. A situation seen in EX is only credited once that same
instruction retires, two cycles later, so a flushed instruction counts for nothing. The one
exception is the bin whose whole point is a flushed branch.
"""

from collections import Counter
from dataclasses import dataclass
from fnmatch import fnmatchcase
from itertools import product

from lib.scoreboard import sources
from model.isa import BRANCHES, INSTRUCTIONS, LOADS, STORES, bits, decode, immediate, signed
from model.rv32i import ACCESS_BYTES, IMMEDIATE_OPERATIONS, OPERATIONS

PRODUCERS = ["alu", "load", "upper", "link"]
CONSUMERS = ["alu", "load", "store", "branch", "jalr"]
OPERANDS = ["rs1", "rs2"]
FORWARD = {0: "regfile", 1: "ex_mem", 2: "mem_wb"}  # fwd_sel_e in rtl/rv32_pkg.sv
SHIFTS = {"sll", "srl", "sra"}


def _all_bins():
    yield from (f"instruction {name}" for name in INSTRUCTIONS)
    for producer, distance, operand, consumer in product(PRODUCERS, "123", [*OPERANDS, "both"], CONSUMERS):
        yield f"dependency {producer} -> {consumer} {operand} distance {distance}"
    for operand in OPERANDS:
        yield f"forwarding {operand} from regfile"
        yield f"forwarding {operand} with ex_mem and mem_wb both matching"
        yield from (f"forwarding {operand} from {s}, {p}" for s, p in product(["ex_mem", "mem_wb"], PRODUCERS))
    for name, taken, direction in product(sorted(BRANCHES), ["taken", "not taken"], ["forward", "backward"]):
        yield f"control {name} {taken} {direction}"
    yield "control branch not taken, misaligned target"
    yield "control branch taken over more than 2 KiB"
    yield "control jal over more than 512 KiB"
    yield "interaction load-use stall feeding a branch"
    yield "interaction branch in a flushed slot"
    yield "interaction store right after a load of the same address"
    for name in OPERATIONS:
        b_corners = ["0", "1-30", "31"] if name in SHIFTS else ["negative", "zero", "positive"]
        yield from (f"data {name} a={a} b={b}" for a, b in product(["negative", "zero", "positive"], b_corners))
    for name, offset, sign in product(sorted(LOADS), "0123", "01"):
        yield f"data {name} offset {offset} sign bit {sign}"


ALL_BINS = list(_all_bins())

# Situations that cannot happen. Hitting one fails the run, so a wrong reason does not go unnoticed.
EXCLUDED = {
    "dependency * -> load rs2 *": "a load has no rs2 operand",
    "dependency * -> load both *": "a load has no rs2 operand",
    "dependency * -> jalr rs2 *": "JALR has no rs2 operand",
    "dependency * -> jalr both *": "JALR has no rs2 operand",
    "forwarding * from ex_mem, load": "the load-use stall keeps the user in ID until the load is in WB",
    "forwarding * from *, link": "a jump flushes two slots, so when its target reaches EX the jump has left WB",
    "data lh offset [13] *": "a misaligned load traps and returns no data",
    "data lhu offset [13] *": "a misaligned load traps and returns no data",
    "data lw offset [123] *": "a misaligned load traps and returns no data",
}


def reason_excluded(name):
    return next((reason for pattern, reason in EXCLUDED.items() if fnmatchcase(name, pattern)), None)


REQUIRED = [name for name in ALL_BINS if not reason_excluded(name)]


@dataclass(frozen=True)
class Pipe:
    """The pipeline signals of one cycle. The names are those in rtl/core.sv."""

    id_valid: int
    id_insn: int
    stall_if_id: int
    ex_valid: int
    ex_redirect: int
    ex_taken: int
    ex_pc: int
    ex_insn: int
    ex_alu_a: int
    ex_alu_b: int
    ex_fwd_rs1: int
    ex_fwd_rs2: int
    mem_valid: int
    mem_rd: int
    mem_insn: int
    wb_valid: int
    wb_rd: int
    wb_insn: int


def producer_kind(name):
    if name in OPERATIONS or name in IMMEDIATE_OPERATIONS:
        return "alu"
    return "load" if name in LOADS else {"lui": "upper", "auipc": "upper", "jal": "link", "jalr": "link"}.get(name)


def consumer_kind(name):
    if name in STORES:
        return "store"
    return "branch" if name in BRANCHES else "jalr" if name == "jalr" else {"alu": "alu", "load": "load"}.get(
        producer_kind(name)
    )


def sign(value):
    return "zero" if value == 0 else "negative" if signed(value) < 0 else "positive"


class Collector:
    def __init__(self):
        self.hits = Counter()
        self._ex = {}  # cycle -> what was in EX
        self._stalls = set()  # cycles with a load-use stall
        self._writers = {}  # register -> (retired index, kind) of its latest writer
        self._retired = 0
        self._previous = None

    def _hit(self, name):
        assert name in _KNOWN, f"no such bin: {name}"
        assert not reason_excluded(name), f"excluded as impossible, but it happened: {name}"
        self.hits[name] += 1

    def step(self, cycle, record, pipe):
        """Record one cycle: its retirement, if any, and the pipeline signals."""
        if record:
            self._retire(cycle, record)
        if pipe.ex_valid:
            self._ex[cycle] = pipe
        if pipe.stall_if_id:
            self._stalls.add(cycle)
        if pipe.ex_redirect and pipe.id_valid and decode(pipe.id_insn) in BRANCHES:
            self._hit("interaction branch in a flushed slot")

    def _retire(self, cycle, record):
        name, pipe = decode(record.insn), self._ex.get(cycle - 2)
        assert pipe and (pipe.ex_pc, pipe.ex_insn) == (record.pc, record.insn), (
            f"cycle {cycle}: the instruction retiring from {record.pc:#x} was not in EX two cycles ago"
        )
        previous, self._previous = self._previous, record
        self._retired += 1
        if record.trap:
            if name in ("ecall", "ebreak"):
                self._hit(f"instruction {name}")
            return
        self._hit(f"instruction {name}")
        self._dependencies(name, record.insn)
        self._forwarding(record.insn, pipe)
        if name in BRANCHES:
            taken = "taken" if pipe.ex_taken else "not taken"
            direction = "backward" if signed(immediate(record.insn, "B")) < 0 else "forward"
            self._hit(f"control {name} {taken} {direction}")
            offset = signed(immediate(record.insn, "B"))
            if not pipe.ex_taken and offset % 4:
                self._hit("control branch not taken, misaligned target")
            if pipe.ex_taken and not -2048 <= offset < 2048:
                self._hit("control branch taken over more than 2 KiB")
            if cycle - 4 in self._stalls and cycle - 3 not in self._ex:
                self._hit("interaction load-use stall feeding a branch")
        elif name == "jal" and not -(1 << 19) <= signed(immediate(record.insn, "J")) < 1 << 19:
            self._hit("control jal over more than 512 KiB")
        elif name in STORES and previous and previous.mem_rmask & record.mem_wmask:
            if previous.mem_addr == record.mem_addr:
                self._hit("interaction store right after a load of the same address")
        elif name in LOADS:
            offset = next(lane for lane in range(4) if record.mem_rmask >> lane & 1)
            top = 8 * (offset + ACCESS_BYTES[name]) - 1
            self._hit(f"data {name} offset {offset} sign bit {record.mem_rdata >> top & 1}")
        elif producer_kind(name) == "alu":
            operation, b = IMMEDIATE_OPERATIONS.get(name, name), pipe.ex_alu_b
            if operation in SHIFTS:
                amount = b & 31
                b_corner = str(amount) if amount in (0, 31) else "1-30"
            else:
                b_corner = sign(b)
            self._hit(f"data {operation} a={sign(pipe.ex_alu_a)} b={b_corner}")
        if record.rd_addr:
            self._writers[record.rd_addr] = (self._retired, producer_kind(name))

    def _dependencies(self, name, insn):
        used = sources(insn)
        rs1, rs2 = bits(insn, 19, 15), bits(insn, 24, 20)
        two = INSTRUCTIONS[name][0] in ("R", "S", "B")
        for register in used & self._writers.keys():
            index, kind = self._writers[register]
            distance = self._retired - index
            if distance <= 3:
                operand = "both" if two and rs1 == rs2 else "rs1" if register == rs1 else "rs2"
                self._hit(f"dependency {kind} -> {consumer_kind(name)} {operand} distance {distance}")

    def _forwarding(self, insn, pipe):
        used = sources(insn) - {0}
        two = INSTRUCTIONS[decode(insn)][0] in ("R", "S", "B")
        for operand, register, select in (
            ("rs1", bits(insn, 19, 15), pipe.ex_fwd_rs1),
            ("rs2", bits(insn, 24, 20), pipe.ex_fwd_rs2),
        ):
            if register not in used or (operand == "rs2" and not two):
                continue
            source = FORWARD[select]
            if source == "regfile":
                self._hit(f"forwarding {operand} from regfile")
            else:
                kind = producer_kind(decode(pipe.mem_insn if source == "ex_mem" else pipe.wb_insn))
                self._hit(f"forwarding {operand} from {source}, {kind}")
            if pipe.mem_valid and pipe.wb_valid and pipe.mem_rd == pipe.wb_rd == register:
                self._hit(f"forwarding {operand} with ex_mem and mem_wb both matching")


_KNOWN = set(ALL_BINS)
