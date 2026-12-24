import os
import random

import cocotb
from cocotb.triggers import Timer


def seeded_rng():
    """Every test draws from this, so PIPEPROOF_SEED alone reproduces a failure."""
    seed = int(os.environ["PIPEPROOF_SEED"])
    cocotb.log.info("PIPEPROOF_SEED=%d", seed)
    return random.Random(seed)


async def settle(dut, **inputs):
    """Drive combinational inputs and wait for the outputs."""
    for name, value in inputs.items():
        getattr(dut, name).value = value
    await Timer(1, unit="ns")


def check(dut, context, **expected):
    actual = {name: getattr(dut, name).value.to_unsigned() for name in expected}
    wrong = {n: f"got {actual[n]:#x}, expected {int(expected[n]):#x}" for n in expected if actual[n] != expected[n]}
    assert not wrong, f"seed={os.environ['PIPEPROOF_SEED']} {context}: {wrong}"
