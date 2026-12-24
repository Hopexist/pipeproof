"""Rerun one random program with waves on: make replay SEED=n"""

from lib.simulate import SEED, build, core_sources, simulate


def test_replay():
    """Start values 0 first, then random ones, like the seed's own runs."""
    build("core", core_sources(), out="replay", waves=True)
    for random_init in (False, True):
        directory = simulate("core", "tb_random", random_init=random_init, out="replay", waves=True)
        print(f"Seed {SEED} passed, random_init={random_init}. Waves: {directory}")
