from typing import Any

from clause_review.domain.calibration import ConfidenceGroup
from clause_review.ui.calibration_chart import calibration_chart
from clause_review.ui.chart_template import TEMPLATE


def traces() -> dict[str, Any]:
    """Return the traces by name."""
    return {trace.name: trace for trace in calibration_chart(GROUPS).data}


GROUPS = {
    "Clause found": [
        ConfidenceGroup(0.4, 0.5, answers=10, right=4),
        ConfidenceGroup(0.99, 1.0, answers=200, right=160),
    ],
    "No clause found": [ConfidenceGroup(0.99, 1.0, answers=100, right=99)],
}


def test_each_group_is_a_dot_at_its_share_in_the_middle_of_its_confidence() -> None:
    found, not_found = traces()["Clause found"], traces()["No clause found"]

    assert list(found.x) == [0.45, 0.995]
    assert list(found.y) == [0.4, 0.8]
    assert list(not_found.y) == [0.99]
    assert found.text[0].startswith("<b>4 of 10 right (40%)</b><br>Clause found")
    assert "Confidence 40% to 50%" in found.text[0]


def test_only_small_groups_are_hollow() -> None:
    found, not_found = traces()["Clause found"], traces()["No clause found"]
    small, large = found.marker.color

    assert small == TEMPLATE.layout.paper_bgcolor
    assert large == found.line.color == found.marker.line.color[0]
    assert list(not_found.marker.color) == [not_found.line.color]


def test_area_goes_along_the_lower_ends_of_the_intervals_and_back_along_the_upper_ones() -> None:
    area = traces()["Clause found: 95% interval"]
    (low, high), (next_low, next_high) = (group.interval for group in GROUPS["Clause found"])

    assert list(area.x) == [0.45, 0.995, 0.995, 0.45]
    assert list(area.y) == [low, next_low, next_high, high]


def test_diagonal_shows_where_the_share_would_be_if_the_confidence_were_right() -> None:
    diagonal, *_ = calibration_chart(GROUPS).data

    assert list(diagonal.x) == list(diagonal.y) == [0, 1]
