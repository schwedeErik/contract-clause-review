import re
from pathlib import Path

from clause_review.ui.planner_chart import planner_chart

COMPONENT = Path(__file__).parents[1] / "viewer" / "src" / "ReviewPlanner.tsx"


def test_the_component_has_data_for_each_trace() -> None:
    code = COMPONENT.read_text(encoding="utf-8")
    (filled,) = re.findall(r"const points.*?= \{\n(.*?)\n  \};", code, re.DOTALL)

    assert [trace.name for trace in planner_chart().data] == [
        "random",
        "checked",
        "random-checked",
        "curve",
        "stem",
        "point",
    ]
    assert {trace.name for trace in planner_chart().data} == set(
        re.findall(r'^    "?([\w-]+)"?: \{', filled, re.MULTILINE)
    )


def test_python_sends_no_data_with_the_chart() -> None:
    assert all(trace.x is None and trace.y is None for trace in planner_chart().data)


def test_labels_cannot_move_the_chart_away_from_the_slider() -> None:
    layout = planner_chart().layout

    assert layout.margin.l > 0
    assert layout.margin.r > 0
    assert layout.xaxis.automargin is layout.yaxis.automargin is False


def test_only_the_curve_has_a_label_for_the_cursor() -> None:
    assert [trace.name for trace in planner_chart().data if trace.hoverinfo != "skip"] == ["curve"]
