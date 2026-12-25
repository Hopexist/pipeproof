"""The generator is checked on the golden model, so no simulator is needed."""

import subprocess
import sys
from collections import Counter
from functools import cache

from lib.generator import PAGE, STORABLE, generate
from model.isa import BRANCHES, INSTRUCTIONS, bits, decode, immediate, signed
from model.rv32i import Rv32i

SEEDS = range(300)


@cache
def trace(seed):
    program = generate(seed)
    return program, list(Rv32i(program.words, program.data).run(3000))  # raises if the program does not finish


def test_the_same_seed_gives_the_same_program_in_another_process():
    code = "from lib.generator import generate; p = generate(7); print(p.words, sorted(p.data.items()))"
    path = {"PYTHONPATH": ":".join(sys.path) if sys.platform != "win32" else ";".join(sys.path)}
    outputs = {
        subprocess.run([sys.executable, "-c", code], env=path | {"PYTHONHASHSEED": h}, capture_output=True, check=True).stdout
        for h in ("1", "2", "3")
    }
    assert len(outputs) == 1 and outputs.pop()


def test_different_seeds_give_different_programs():
    assert len({tuple(generate(seed).words) for seed in SEEDS}) == len(SEEDS)


def test_every_program_finishes_at_its_planned_end():
    for seed in SEEDS:
        program, records = trace(seed)
        assert [r.trap for r in records].count(True) == 1 and records[-1].pc == program.end, seed


def test_memory_accesses_stay_in_range():
    for seed in SEEDS:
        program, records = trace(seed)
        for r in records:
            if r.mem_rmask | r.mem_wmask:
                assert program.base <= r.mem_addr < program.base + PAGE, seed
            if r.mem_wmask:
                assert r.mem_addr - program.base in STORABLE, seed


def test_programs_write_x0_and_branch_both_ways():
    x0_writes, branches = 0, Counter()
    for seed in SEEDS:
        for r in trace(seed)[1]:
            name = decode(r.insn)
            if name in BRANCHES:
                branches[name, signed(immediate(r.insn, "B")) < 0, r.next_pc != r.pc + 4] += 1
            elif name and INSTRUCTIONS[name][0] in ("R", "I", "U", "J") and bits(r.insn, 11, 7) == 0:
                x0_writes += 1
    assert x0_writes > len(SEEDS)
    assert len(branches) == 6 * 2 * 2 and min(branches.values()) >= 10, branches


def test_programs_end_in_every_kind_of_trap():
    ends = Counter(decode(trace(seed)[1][-1].insn) for seed in SEEDS)
    assert {"ecall", "ebreak", None, "jal", "jalr"} <= ends.keys(), ends
    assert ends.keys() & {"lw", "lh", "lhu"} and ends.keys() & {"sw", "sh"} and ends.keys() & BRANCHES, ends
    assert ends["ecall"] < len(SEEDS) * 0.7


def test_younger_instructions_with_side_effects_follow_every_trap():
    for seed in SEEDS:
        program, records = trace(seed)
        # The last instruction inside the program: the one that traps, or the jump out to it.
        last = next(r.pc for r in reversed(records) if r.pc // 4 < len(program.words))
        after = {decode(word) for word in program.words[last // 4 + 1 :]}
        assert "sw" in after and "addi" in after, seed


def test_branches_and_jumps_use_the_whole_offset_range():
    seen = Counter()
    for seed in SEEDS:
        for r in trace(seed)[1]:
            name = decode(r.insn)
            if name in BRANCHES or name == "jal":
                kind, reach = ("B", 2048) if name in BRANCHES else ("J", 1 << 19)
                offset = signed(immediate(r.insn, kind))
                taken = r.trap or r.next_pc != r.pc + 4
                seen[kind, taken, "misaligned" if offset % 4 else "aligned", not -reach <= offset < reach] += 1
    wanted = {("B", taken, a, far) for taken in (True, False) for a in ("aligned", "misaligned") for far in (True, False)}
    wanted |= {("J", True, a, far) for a in ("aligned", "misaligned") for far in (True, False)}
    assert wanted <= seen.keys(), wanted - seen.keys()


def test_illegal_endings_come_from_all_over_the_encoding_space():
    illegal = {r.insn for seed in SEEDS for r in trace(seed)[1] if decode(r.insn) is None and r.insn}
    near = {w for w in illegal if any(decode(w ^ 1 << bit) for bit in range(32))}
    assert len(illegal) >= 15 and len(near) >= 10 and len({w & 0x7F for w in near}) >= 6
