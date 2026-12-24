import pytest

from lib.simulate import ROOT, build, simulate
from merge_coverage import kind_of, parse


@pytest.fixture(scope="session", autouse=True)
def core():
    """One build, shared by every test in this file."""
    package = ROOT / "rtl" / "rv32_pkg.sv"
    build("core", [package, *sorted(set((ROOT / "rtl").glob("*.sv")) - {package}), ROOT / "tb" / "core_sva.sv"])


def run(testbench, capsys):
    for random_init in (False, True):
        results = simulate("core", testbench, random_init=random_init) / "results.txt"
        if not random_init:
            with capsys.disabled():
                print(f"\n{results.read_text()}", end="")


def test_directed(capsys):
    run("tb_core", capsys)


def test_rv32ui(capsys):
    """Needs 'make official' first, which builds the programs."""
    assert len(list((ROOT / "build" / "official" / "rv32ui").glob("*.text"))) >= 41, "run 'make official' first"
    run("tb_rv32ui", capsys)


def test_nothing_is_covered_before_reset_ends(capsys):
    data = simulate("core", "tb_reset") / "coverage.dat"
    early = [f"{f['f']}:{f['l']} {kind_of(f)} {f['o']}" for f, count in parse(data.read_text()) if count]
    data.unlink()
    with capsys.disabled():
        print(f"\npoints covered by reset alone: {len(early)}", *early[:12], sep="\n  ")
    assert not early
