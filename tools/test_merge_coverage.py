import pytest

from lib.coverage import ALL_BINS, REQUIRED
from merge_coverage import ROOT, counted, failures, functional, summarize


def point(kind, line, count, hier="TOP.a", file="rtl/a.sv"):
    fields = {"f": file, "l": line, "page": f"v_{kind}/a", "o": "block", "h": hier}
    return "C '" + "".join(f"\x01{k}\x02{v}" for k, v in fields.items()) + f"' {count}\n"


def test_counts_hit_points_by_kind():
    text = "# SystemC::Coverage-3\n" + point("line", 1, 5) + point("line", 2, 0) + point("branch", 3, 1)
    assert summarize(text)["total"] == {
        "branch": {"hit": 1, "total": 1, "percent": 100.0},
        "line": {"hit": 1, "total": 2, "percent": 50.0},
    }


def test_instances_of_one_module_share_a_point():
    text = point("line", 1, 0, "TOP.a") + point("line", 1, 2, "TOP.b")
    assert summarize(text)["total"]["line"] == {"hit": 1, "total": 1, "percent": 100.0}


def test_reports_each_file_and_what_was_missed():
    text = point("line", 1, 1) + point("branch", 7, 0, file="rtl/b.sv") + point("toggle", 9, 0)
    report = summarize(text)
    assert report["files"]["rtl/a.sv"]["line"]["percent"] == 100.0
    assert report["files"]["rtl/b.sv"]["branch"]["percent"] == 0.0
    assert report["missed"] == {"gated": ["rtl/b.sv:7 branch block"], "not_gated": ["rtl/a.sv:9 toggle block"]}


def test_missed_points_are_sorted_by_line_and_use_repo_paths():
    file = str(ROOT / "rtl" / "a.sv")
    text = point("toggle", 10, 0, file=file) + point("toggle", 9, 0, file=file)
    assert summarize(text)["missed"]["not_gated"] == ["rtl/a.sv:9 toggle block", "rtl/a.sv:10 toggle block"]


@pytest.mark.parametrize("text", ["", "garbage\n"])
def test_refuses_empty_or_unknown_input(text):
    with pytest.raises(ValueError):
        summarize(text)


FULL = functional([("tb_random", 1, None, dict.fromkeys(REQUIRED, 1))])


def test_full_coverage_passes_the_gate():
    assert failures(summarize(point("line", 1, 1) + point("toggle", 2, 0)), FULL) == []


@pytest.mark.parametrize("kind", ["line", "branch"])
def test_one_missed_line_or_branch_fails_the_gate(kind):
    assert failures(summarize(point("line", 1, 1) + point(kind, 2, 0)), FULL) == ["1 line or branch points missed"]


def test_one_missed_bin_fails_the_gate():
    report = functional([("tb_random", 1, None, dict.fromkeys(REQUIRED[1:], 1))])
    assert report["missed"] == [REQUIRED[0]]
    assert failures(summarize(point("line", 1, 1)), report) == ["1 functional bins missed"]


def test_functional_report_keeps_random_programs_apart():
    runs = [("tb_random", 7, None, {REQUIRED[0]: 2, REQUIRED[2]: 1}), ("tb_core", 1, "branches", {REQUIRED[0]: 1, REQUIRED[1]: 1})]
    report = functional(runs)
    assert (report["total"]["hit"], report["random_only"]["hit"], report["random_programs"]) == (3, 2, 1)
    assert report["hits"][REQUIRED[0]] == 3
    assert [report["examples"][b]["program"] for b in REQUIRED[:3]] == ["branches", "branches", None]
    assert report["examples"][REQUIRED[2]]["seed"] == 7 and REQUIRED[3] not in report["examples"]
    assert report["total"]["total"] == len(REQUIRED) and len(report["excluded"]) == len(ALL_BINS) - len(REQUIRED)
    assert all(report["excluded"].values())


def test_random_start_values_and_replays_are_not_counted():
    assert counted(ROOT / "build/core/tb_core/seed_1/coverage.dat")
    assert not counted(ROOT / "build/core/tb_core/seed_1_random_init/coverage.dat")
    assert not counted(ROOT / "build/replay/tb_random/seed_1/coverage.dat")
    assert not counted(ROOT / "build/bugs/B01/tb_random/seed_1/functional.jsonl")
