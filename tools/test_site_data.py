import re

import pytest

from asm import assemble
from site_data import ROOT, block_tests, bug_table, bugs, reads

BLIND = ROOT / "bugs" / "blind"
FRESH = ROOT / "bugs" / "fresh"


def test_the_site_plants_fifteen_bugs():
    ids = [bug["id"] for bug in bugs()]
    assert ids == [f"B{i:02}" for i in range(1, 13)] + ["X01", "X04", "X06"]
    assert all(bug["path"].exists() for bug in bugs())


def test_first_blind_run():
    table = bug_table(BLIND / "first_run.txt")
    assert (table["caught"], table["total"], table["commit"]) == (7, 10, "ea71166")
    missed = [bug for bug, row in table["rows"].items() if all(cell["where"] == "SURVIVED" for cell in row.values())]
    assert missed == ["X01", "X04", "X06"]
    assert table["rows"]["X03"]["rv32ui"] == {"where": "slt, cycle 73", "by": "scoreboard: wrong rd_wdata"}
    assert table["rows"]["X02"]["random"]["where"] == "seed 1, cycle 174"


def test_after_the_fixes():
    blind, listed = bug_table(BLIND / "after_fix.txt"), bug_table(ROOT / "bugs" / "after_fix.txt")
    assert (blind["caught"], blind["total"]) == (10, 10) and (listed["caught"], listed["total"]) == (12, 12)
    for row in [*blind["rows"].values(), *listed["rows"].values()]:
        assert any(cell["where"] != "SURVIVED" for cell in row.values())


def test_a_directed_program_now_catches_each_survivor():
    rows = bug_table(BLIND / "after_fix.txt")["rows"]
    where = {bug: rows[bug]["directed"]["where"].split(",")[0] for bug in ("X01", "X04", "X06")}
    assert where == {"X01": "far_branch", "X04": "branch_not_taken_misaligned", "X06": "illegal_slli"}


def test_second_round_matches_the_run_that_came_with_the_bugs():
    table = bug_table(FRESH / "ci_run.txt")
    assert (table["caught"], table["total"], table["byRandom"], table["commit"]) == (10, 10, 8, "15773d4")
    # Same bugs, suites, seeds, cycles and messages. Only the running time may differ.
    ours, theirs = (
        [line.rstrip() for line in (FRESH / name).read_text(encoding="utf-8").splitlines() if re.match(r"Y\d\d |caught ", line)]
        for name in ("ci_run.txt", "first_run.txt")
    )
    assert len(ours) == 21 and ours == theirs


def test_readme_shows_the_recorded_scores():
    names = ("after_fix.txt", "blind/first_run.txt", "blind/after_fix.txt", "fresh/ci_run.txt")
    listed, first, after, second = (bug_table(ROOT / "bugs" / name) for name in names)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for row, table in (
        ("| Listed bugs | {caught} of {total} caught, {byRandom} by random programs alone |", listed),
        ("| Blind bugs | {caught} of {total} by the whole-core tests on the first run |", first),
        ("| Blind bugs, after the fixes | {caught} of {total} by the whole-core tests |", after),
        ("| Second round | {caught} of {total} by the whole-core tests on the first run |", second),
    ):
        lines = [line for line in readme.splitlines() if line.startswith(row.format(**table))]
        assert len(lines) == 1 and lines[0].endswith(f"commit {table['commit']} |")


def test_a_cut_off_table_is_refused(tmp_path):
    lines = (BLIND / "first_run.txt").read_text(encoding="utf-8").splitlines(keepends=True)
    (tmp_path / "cut.txt").write_text("".join(line for line in lines if not line.startswith("X07")), encoding="utf-8")
    with pytest.raises(ValueError):
        bug_table(tmp_path / "cut.txt")


def test_block_tests_caught_what_the_whole_core_tests_missed():
    table = block_tests(BLIND / "block_tests.txt")
    assert {bug: row["failed"] for bug, row in table["rows"].items()} == {
        "X01": ["imm_gen"], "X04": ["branch_unit"], "X06": ["decoder"],
    }  # fmt: skip
    assert "expected 0xffe" in table["rows"]["X01"]["message"] and table["commit"] == "e9371fa"


@pytest.mark.parametrize("line, used", [("add a0, a1, a2", 3), ("addi a0, a1, 1", 1), ("sw a0, 0(a1)", 3), ("lui a0, 1", 0), ("ecall", 0)])
def test_registers_that_an_instruction_reads(line, used):
    assert reads(assemble(line)[0]) == used
