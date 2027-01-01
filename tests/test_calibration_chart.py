from typing import Any

from clause_review.domain.calibration import ConfidenceGroup
from clause_review.ui.calibration_chart import calibration_chart


def traces() -> dict[str, Any]:
    """Return the traces with data by name, and those for the legend with "legend: " before it."""
    return {
        ("legend: " if trace.x == (None,) else "") + trace.name: trace
        for trace in calibration_chart(GROUPS).data
    }


GROUPS = {
    "Clause found": [
        ConfidenceGroup(0.4, 0.5, answers=10, right=4),
        ConfidenceGroup(0.99, 1.0, answers=200, right=160),
    ],
    "No clause found": [ConfidenceGroup(0.99, 1.0, answers=100, right=99)],
}


def test_each_group_is_a_dot_at_its_share_in_the_row_of_its_confidence() -> None:
    found, not_found = traces()["Clause found"], traces()["No clause found"]
    axis = calibration_chart(GROUPS).layout.yaxis

    assert list(axis.ticktext) == ["40% to 50%", "99% or more"]
    assert (found.name, list(found.x)) == ("Clause found", [0.4, 0.8])
    assert [round(y) for y in found.y] == [0, 1]
    assert (not_found.name, list(not_found.x)) == ("No clause found", [0.99])
    assert found.y[1] != not_found.y[0]
    assert "4 of 10 right (40%)" in found.text[0]


def test_only_small_groups_are_hollow() -> None:
    assert list(traces()["Clause found"].marker.symbol) == ["circle-open", "circle"]
    assert list(traces()["No clause found"].marker.symbol) == ["diamond"]


def test_legend_shows_a_filled_dot_for_each_result_and_a_hollow_one_for_few_answers() -> None:
    # Plotly would take the symbol of the first group, which is often a small one.
    symbols = {name: t.marker.symbol for name, t in traces().items() if name.startswith("legend: ")}

    assert symbols == {
        "legend: Clause found": "circle",
        "legend: No clause found": "diamond",
        "legend: Fewer than 30 answers": "circle-open",
    }
    assert not traces()["Clause found"].showlegend


def test_lines_show_the_interval_around_the_share() -> None:
    found = traces()["Clause found"]
    low, high = GROUPS["Clause found"][0].interval

    assert found.x[0] - found.error_x.arrayminus[0] == low
    assert found.x[0] + found.error_x.array[0] == high


def test_bars_show_where_the_share_would_be_if_the_confidence_were_right() -> None:
    reference, *_ = calibration_chart(GROUPS).data

    assert list(reference.base) == [0.4, 0.99]
    assert [round(width, 2) for width in reference.x] == [0.1, 0.01]
