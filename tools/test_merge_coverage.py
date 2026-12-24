import pytest

from merge_coverage import ROOT, summarize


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
