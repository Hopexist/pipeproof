import pytest

from merge_coverage import summarize


def point(kind, line, count, hier="TOP.a"):
    fields = {"f": "rtl/a.sv", "l": line, "page": f"v_{kind}/a", "o": "block", "h": hier}
    return "C '" + "".join(f"\x01{k}\x02{v}" for k, v in fields.items()) + f"' {count}\n"


def test_counts_hit_points_by_kind():
    text = "# SystemC::Coverage-3\n" + point("line", 1, 5) + point("line", 2, 0) + point("branch", 3, 1)
    assert summarize(text) == {
        "branch": {"hit": 1, "total": 1, "percent": 100.0},
        "line": {"hit": 1, "total": 2, "percent": 50.0},
    }


def test_instances_of_one_module_share_a_point():
    text = point("line", 1, 0, "TOP.a") + point("line", 1, 2, "TOP.b")
    assert summarize(text)["line"] == {"hit": 1, "total": 1, "percent": 100.0}


@pytest.mark.parametrize("text", ["", "garbage\n"])
def test_refuses_empty_or_unknown_input(text):
    with pytest.raises(ValueError):
        summarize(text)
