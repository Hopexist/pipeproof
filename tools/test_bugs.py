"""Only a scoreboard mismatch or an assertion may count as a catch."""

import pytest

from bugs import classify

START = "  100.00ns INFO     cocotb.regression      running tb_core.directed/name=branches (2/9)\n"
FAILED = "Command failed with return code: 1"


def test_a_scoreboard_mismatch_is_a_catch():
    result = classify("1 of 1 failed", START + "  lib.scoreboard.Mismatch: cycle 32: wrong rd_wdata\n")
    assert result == {"outcome": "caught", "program": "branches", "cycle": 32, "by": "scoreboard: wrong rd_wdata"}


def test_an_assertion_is_a_catch_in_the_cycle_that_broke_it():
    log = START + "[120000] %Error: core_sva.sv:30: Assertion failed in core.core_sva_i.a_flush_ex: 'assert' failed.\n"
    assert classify(FAILED, log) == {"outcome": "caught", "program": "branches", "cycle": 1, "by": "assertion a_flush_ex"}


def test_a_testbench_assertion_is_a_catch_and_is_named():
    result = classify("1 of 1 failed", START + "  AssertionError: fetch from misaligned address 0x5\n")
    assert (result["outcome"], result["by"]) == ("caught", "testbench assertion: fetch from misaligned address 0x5")


def test_the_first_failure_decides():
    log = START + "Mismatch: cycle 9: wrong pc\n" + "Mismatch: cycle 5: wrong insn\n"
    assert classify("2 of 9 failed", log)["cycle"] == 9


@pytest.mark.parametrize("code", [124, 137])
def test_a_timeout_is_not_a_catch(code):
    log = START + "Mismatch: cycle 9: wrong pc\n"
    assert classify(f"Command failed with return code: {code}", log)["outcome"] == "timeout"


@pytest.mark.parametrize("log", ["", START + "TypeError: bad\n", START + "%Error: did not converge\n"])
def test_a_crash_is_an_error_not_a_catch(log):
    assert classify(FAILED, log)["outcome"] == "error"
