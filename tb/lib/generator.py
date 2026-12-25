"""Random programs, biased towards hazards. One seed always gives the same program.

Registers come from a pool of five, so instructions keep depending on each other. Loops are
bounded by a counter outside the pool. Every data access lands in one 4 KiB page.
"""

import random
from dataclasses import dataclass

from asm import ABI_NAMES, assemble
from lib.coverage import REQUIRED
from model.isa import BRANCHES, CORNERS, INSTRUCTIONS, LOADS, MASK32, STORES, decode, immediate, signed
from model.rv32i import ACCESS_BYTES, IMMEDIATE_OPERATIONS, OPERATIONS

PAGE = 4096
STORABLE = range(1024, 2048)  # offsets in the page that programs write; below are the tables
TABLES = range(0, 1024, 4)  # words that hold a code or data address for a load to fetch
BASE, COUNTER = "s0", "s1"  # never in the pool

# Sorted, because the order of a set differs from one Python process to the next.
REG_OPS, IMM_OPS = sorted(OPERATIONS), sorted(IMMEDIATE_OPERATIONS)
BRANCH_OPS, LOAD_OPS, STORE_OPS = sorted(BRANCHES), sorted(LOADS), sorted(STORES)

# (producer, consumer, operand, distance) of every dependency that can happen.
PAIRS = [(w[1], w[3], w[4], int(w[6])) for w in map(str.split, REQUIRED) if w[0] == "dependency"]


@dataclass(frozen=True)
class Program:
    words: list
    data: dict  # byte address -> byte
    base: int  # address of the data page
    end: int  # address of the instruction that traps
    source: str


def generate(seed):
    return _Generator(random.Random(seed)).program()


class _Generator:
    def __init__(self, rng):
        self.rng = rng
        self.lines = []
        self.pc = 0
        self.labels = 0
        self.data = {}
        self.slots = list(TABLES)
        # Page 0 is common because only there can a link value serve as a data address.
        self.base = rng.choice([0, 0, 0x10000, rng.randrange(1 << 20) << 12])
        self.pool = rng.sample([r for r in ABI_NAMES.split() if r not in ("zero", BASE, COUNTER)], 5)

    def program(self):
        for offset in range(0, PAGE, 4):
            self.poke(offset, self.rng.choice([*CORNERS, self.rng.getrandbits(32)]))
        self.emit(f"lui {BASE}, {self.base >> 12}")
        for register in self.pool:
            self.emit(f"addi {register}, zero, {self.imm()}")
        blocks = [self.pair, self.simple, self.forward_branch, self.loop, self.double_write, self.load_store, self.corner, self.wild_branch]
        for _ in range(self.rng.randint(40, 60)):
            self.rng.choices(blocks, [20, 4, 3, 2, 2, 1, 2, 1])[0]()
        end = self.trap()
        for register in self.rng.sample(self.pool, 2):  # younger than the trap: must have no effect
            self.emit(f"addi {register}, {register}, 1")
            self.emit(f"sw {register}, {self.rng.choice(STORABLE[::4])}({BASE})")
        source = "\n".join(self.lines)
        return Program(assemble(source), self.data, self.base, end, source)

    # ---- small helpers

    def emit(self, line):
        """Add one real instruction. Pseudo-instructions could be two, which would upset self.pc."""
        self.lines.append(line)
        self.pc += 4

    def label(self):
        self.labels += 1
        return f"L{self.labels}"

    def place(self, label):
        self.lines.append(f"{label}:")

    def poke(self, offset, word):
        for i in range(4):
            self.data[self.base + offset + i] = word >> 8 * i & 0xFF

    def table_word(self, word):
        """Put a word where only a table load reads it, and return its offset."""
        offset = self.slots.pop()
        self.poke(offset, word & MASK32)
        return offset

    def imm(self):
        return self.rng.choice([0, 1, -1, 2047, -2048, self.rng.randint(-2048, 2047)])

    def pick(self, avoid=()):
        return self.rng.choice([r for r in self.pool if r not in avoid])

    def source(self, avoid=()):
        return "zero" if self.rng.random() < 0.1 else self.pick(avoid)

    def dest(self, avoid=()):
        return "zero" if self.rng.random() < 0.1 else self.pick(avoid)

    def address(self, op, offsets=STORABLE):
        """An aligned offset in the data page for this load or store."""
        return self.rng.choice(offsets[:: ACCESS_BYTES[op]])

    # ---- single instructions

    def alu(self, rd, a=None, b=None):
        a = a or self.source()
        if b or self.rng.random() < 0.5:
            self.emit(f"{self.rng.choice(REG_OPS)} {rd}, {a}, {b or self.source()}")
        else:
            op = self.rng.choice(IMM_OPS)
            shift = op in ("slli", "srli", "srai")
            self.emit(f"{op} {rd}, {a}, {self.rng.choice([0, 31, self.rng.randrange(32)]) if shift else self.imm()}")

    def load(self, rd):
        op = self.rng.choice(LOAD_OPS)
        self.emit(f"{op} {rd}, {self.address(op)}({BASE})")

    def store(self, rs2):
        op = self.rng.choice(STORE_OPS)
        self.emit(f"{op} {rs2}, {self.address(op)}({BASE})")

    def upper(self, rd):
        self.emit(f"{self.rng.choice(['lui', 'auipc'])} {rd}, {self.rng.choice([0, 0x80000, self.rng.randrange(1 << 20)])}")

    def simple(self, avoid=()):
        """Any instruction that neither jumps nor writes a register in avoid."""
        kind = self.rng.choices(["alu", "load", "store", "upper", "fence"], [6, 2, 2, 1, 0.3])[0]
        if kind == "store":
            self.store(self.source())
        elif kind == "fence":
            self.emit("fence")
        else:
            getattr(self, kind)(self.dest(avoid))

    # ---- blocks

    def corner(self):
        self.emit(f"lw {self.pick()}, {self.table_word(self.rng.choice(CORNERS))}({BASE})")

    def double_write(self):
        rd = self.pick()
        for _ in range(2):
            self.rng.choice([self.alu, self.load, self.upper])(rd)
        self.alu(self.dest(), *self.rng.choice([(rd, None), (self.source(), rd), (rd, rd)]))

    def load_store(self):
        load, store = self.rng.choice(LOAD_OPS), self.rng.choice(STORE_OPS)
        offset = self.rng.choice(STORABLE[::4])
        self.emit(f"{load} {self.dest()}, {offset}({BASE})")
        self.emit(f"{store} {self.source()}, {offset}({BASE})")

    def branch(self, target, a=None, b=None):
        a = a or self.source()
        b = b or (a if self.rng.random() < 0.2 else self.source())
        self.emit(f"{self.rng.choice(BRANCH_OPS)} {a}, {b}, {target}")

    def raw(self, name, register=None):
        """The instruction with random operand bits. The assembler refuses some legal offsets."""
        _, mask, match = INSTRUCTIONS[name]
        word = match | self.rng.getrandbits(32) & ~mask
        if register:  # as rs1 and as rs2
            number = ABI_NAMES.split().index(register)
            word = word & ~(0x3FF << 15) | number << 15 | number << 20
        return word

    def wild_branch(self):
        """A branch that is never taken, to anywhere: its target must not matter."""
        self.emit(f".word {self.raw(self.rng.choice(['bne', 'blt', 'bltu']), self.source()):#x}")

    def forward_branch(self, a=None, b=None):
        target = self.label()
        self.branch(target, a, b)
        for _ in range(self.rng.randint(0, 4)):
            self.rng.choices([self.simple, lambda: self.branch(target)], [3, 1])[0]()
        self.place(target)

    def loop(self):
        """A backward branch on random values. The counter ends the loop whatever they are."""
        top, out = self.label(), self.label()
        self.emit(f"addi {COUNTER}, zero, {self.rng.randint(2, 4)}")
        self.place(top)
        for _ in range(self.rng.randint(1, 4)):
            self.simple()
        self.emit(f"addi {COUNTER}, {COUNTER}, -1")
        self.emit(f"beq {COUNTER}, zero, {out}")
        self.branch(top)
        self.place(out)

    def pair(self):
        """One instruction that uses the result of another, one to three instructions later."""
        producer, consumer, operand, distance = self.rng.choice(PAIRS)
        needs_address = consumer == "load" or (consumer == "store" and operand != "rs2")
        if needs_address and producer == "link" and self.base:
            producer = "alu"
        rd = self.pick()
        op = self.rng.choice(LOAD_OPS if consumer == "load" else STORE_OPS)
        over = self.rng.randint(0, 2)  # instructions that a jump skips
        if needs_address:
            wanted = self.base + self.address(op)
            value = self.produce_near(producer, rd, wanted, self.base)
        elif consumer == "jalr":
            # A linking producer is one instruction as well, so the JALR sits at a known place.
            wanted = self.pc + 4 * (distance + 1 + over)
            value = self.produce_near(producer, rd, wanted, 0)
        else:
            self.produce_any(producer, rd)
        for _ in range(distance - 1):
            self.simple(avoid=[rd])

        other = self.source([rd])
        a, b = {"rs1": (rd, other), "rs2": (other, rd), "both": (rd, rd)}[operand]
        if consumer == "alu":
            self.alu(self.dest(), a, b)
        elif consumer == "branch":
            self.forward_branch(a, b)
        elif consumer == "jalr":
            odd = self.rng.random() < 0.2  # JALR clears bit 0 of the target
            self.emit(f"jalr {self.dest()}, {signed(wanted - value) + odd}({rd})")
            for _ in range(over):
                self.simple()
            assert self.pc == wanted
        elif needs_address:
            register = self.dest() if consumer == "load" else b
            self.emit(f"{op} {register}, {signed(wanted - value)}({rd})")
        else:
            self.store(rd)

    def produce_any(self, producer, rd):
        if producer == "link":
            self.link(rd)
        else:
            getattr(self, producer)(rd)

    def link(self, rd):
        """Jump to the next instruction, so the return address is the only effect."""
        if self.rng.random() < 0.5 and self.pc + 4 < 2048:
            self.emit(f"jalr {rd}, {self.pc + 4}(zero)")
        else:
            target = self.label()
            self.emit(f"jal {rd}, {target}")
            self.place(target)

    def produce_near(self, producer, rd, wanted, page):
        """Leave a value in rd that a 12-bit offset can turn into wanted. Return the value."""
        near = wanted + self.rng.randint(-64, 64)
        if producer == "alu":
            self.emit(f"addi {rd}, {BASE if page else 'zero'}, {min(near - page, 2047)}")
            return page + min(near - page, 2047)
        if producer == "load":
            self.emit(f"lw {rd}, {self.table_word(near)}({BASE})")
            return near
        if producer == "upper":
            pc = self.pc
            op = self.rng.choice(["lui", "auipc"])
            self.emit(f"{op} {rd}, {page >> 12}")
            return page + pc if op == "auipc" else page
        self.link(rd)
        return self.pc

    def trap(self):
        """End the program, and return the address of the instruction that traps."""
        kind = self.rng.choices(["ecall", "ebreak", "illegal", "load", "store", "leave", "jalr"], [5, 1, 2, 1, 1, 4, 1])[0]
        end = self.pc
        if kind in ("ecall", "ebreak"):
            self.emit(kind)
        elif kind == "illegal":
            self.emit(f".word {self.illegal():#x}")
        elif kind in ("load", "store"):
            op = self.rng.choice(["lh", "lhu", "lw"] if kind == "load" else ["sh", "sw"])
            self.emit(f"{op} {self.pick()}, {self.address(op) + 1}({BASE})")
        elif kind == "jalr":
            self.emit(f"jalr {self.pick()}, {end + 10}(zero)" if end + 10 < 2048 else "ecall")
        else:
            end = self.leave()
        return end

    def illegal(self):
        """A legal instruction with one fixed bit flipped, or any word at all."""
        while True:
            _, mask, _ = INSTRUCTIONS[name := self.rng.choice(sorted(INSTRUCTIONS))]
            word = self.raw(name) ^ 1 << self.rng.choice([bit for bit in range(32) if mask >> bit & 1])
            word = self.rng.choice([word, word, self.rng.getrandbits(32)])
            if decode(word) is None:
                return word

    def leave(self):
        """Jump out of the program, using any offset. The target traps, or the jump if it is misaligned."""
        name = self.rng.choice(["jal", "beq", "bge", "bgeu"])
        while True:
            word = self.raw(name, None if name == "jal" else self.source())
            target = (self.pc + immediate(word, "J" if name == "jal" else "B")) & MASK32
            if target >= self.pc + 20:  # past the four instructions after this one
                break
        trapping = self.pc if target % 4 else target
        self.emit(f".word {word:#x}")
        return trapping
