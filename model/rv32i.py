"""Golden RV32I model: one instruction per step, written from the RISC-V unprivileged spec.

Choices the spec leaves to the platform (see "Simplified" in PLAN.md):
- Registers and memory start at 0, and execution starts at address 0.
- Instruction and data memory are separate. A fetch outside the program reads 0, which is illegal.
- ECALL, EBREAK, illegal instructions and misaligned accesses trap. A trap writes nothing,
  reports next_pc = pc, and halts the core.
"""

from dataclasses import dataclass

from model.isa import BRANCHES, INSTRUCTIONS, LOADS, MASK32, STORES, bits, decode, immediate, signed


@dataclass(frozen=True)
class Retire:
    """One retired instruction, with RVFI meanings. Unused fields and byte lanes are 0."""

    order: int
    insn: int
    pc: int
    next_pc: int
    rd_addr: int = 0
    rd_wdata: int = 0
    mem_addr: int = 0  # word aligned; the masks select byte lanes
    mem_rmask: int = 0
    mem_wmask: int = 0
    mem_rdata: int = 0
    mem_wdata: int = 0
    trap: bool = False


OPERATIONS = {
    "add": lambda a, b: a + b,
    "sub": lambda a, b: a - b,
    "sll": lambda a, b: a << (b & 31),
    "slt": lambda a, b: int(signed(a) < signed(b)),
    "sltu": lambda a, b: int(a < b),
    "xor": lambda a, b: a ^ b,
    "srl": lambda a, b: a >> (b & 31),
    "sra": lambda a, b: signed(a) >> (b & 31),
    "or": lambda a, b: a | b,
    "and": lambda a, b: a & b,
}
IMMEDIATE_OPERATIONS = {
    "addi": "add", "slti": "slt", "sltiu": "sltu", "xori": "xor", "ori": "or",
    "andi": "and", "slli": "sll", "srli": "srl", "srai": "sra",
}  # fmt: skip
CONDITIONS = {
    "beq": lambda a, b: a == b,
    "bne": lambda a, b: a != b,
    "blt": lambda a, b: signed(a) < signed(b),
    "bge": lambda a, b: signed(a) >= signed(b),
    "bltu": lambda a, b: a < b,
    "bgeu": lambda a, b: a >= b,
}
ACCESS_BYTES = {"lb": 1, "lbu": 1, "sb": 1, "lh": 2, "lhu": 2, "sh": 2, "lw": 4, "sw": 4}


class Rv32i:
    def __init__(self, program, data=None):
        self.program = list(program)
        self.dmem = dict(data or {})  # byte address -> byte
        self.regs = [0] * 32
        self.pc = 0
        self.order = 0
        self.halted = False

    def run(self, limit):
        """Yield retire records until the core halts."""
        for _ in range(limit):
            yield self.step()
            if self.halted:
                return
        raise RuntimeError(f"no trap within {limit} instructions")

    def fetch(self):
        index = self.pc // 4
        return self.program[index] if index < len(self.program) else 0

    def step(self):
        if self.halted:
            raise RuntimeError("the core has halted")
        insn = self.fetch()
        effects = self._execute(insn)
        if effects is None:
            self.halted = True
            effects = {"next_pc": self.pc, "trap": True}
        record = Retire(order=self.order, insn=insn, pc=self.pc, **effects)
        if record.rd_addr:
            self.regs[record.rd_addr] = record.rd_wdata
        for lane in range(4):
            if record.mem_wmask >> lane & 1:
                self.dmem[record.mem_addr + lane] = record.mem_wdata >> 8 * lane & 0xFF
        self.pc = record.next_pc
        self.order += 1
        return record

    def _execute(self, insn):
        """Return the retire fields this instruction sets, or None if it traps."""
        name = decode(insn)
        if name in (None, "ecall", "ebreak"):
            return None
        fmt = INSTRUCTIONS[name][0]
        imm = immediate(insn, fmt) if fmt in ("I", "S", "B", "U", "J") else 0
        a, b = self.regs[bits(insn, 19, 15)], self.regs[bits(insn, 24, 20)]
        next_pc, result, memory = self.pc + 4, None, {}

        if name in OPERATIONS:
            result = OPERATIONS[name](a, b)
        elif name in IMMEDIATE_OPERATIONS:
            result = OPERATIONS[IMMEDIATE_OPERATIONS[name]](a, imm)
        elif name == "lui":
            result = imm
        elif name == "auipc":
            result = self.pc + imm
        elif name in ("jal", "jalr"):
            result = self.pc + 4
            next_pc = self.pc + imm if name == "jal" else (a + imm) & ~1
        elif name in BRANCHES:
            if CONDITIONS[name](a, b):
                next_pc = self.pc + imm
        elif name in LOADS | STORES:
            address, size = (a + imm) & MASK32, ACCESS_BYTES[name]
            if address % size:
                return None
            lane = address % 4
            mask = ((1 << size) - 1) << lane
            memory["mem_addr"] = address - lane
            if name in STORES:
                memory |= {"mem_wmask": mask, "mem_wdata": (b & (1 << 8 * size) - 1) << 8 * lane}
            else:
                value = sum(self.dmem.get(address + i, 0) << 8 * i for i in range(size))
                memory |= {"mem_rmask": mask, "mem_rdata": value << 8 * lane}
                result = signed(value, 8 * size) if name in ("lb", "lh") else value
        else:
            assert name == "fence"

        next_pc &= MASK32
        if next_pc % 4:
            return None
        rd = bits(insn, 11, 7)
        if result is None or rd == 0:
            return {"next_pc": next_pc, **memory}
        return {"next_pc": next_pc, "rd_addr": rd, "rd_wdata": result & MASK32, **memory}
