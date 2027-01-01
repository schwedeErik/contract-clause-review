"""The chart that compares the confidence with the share of right answers."""

from collections.abc import Mapping, Sequence

import plotly.graph_objects as go

from clause_review.domain.calibration import ConfidenceGroup
from clause_review.ui.chart_template import (
    DOTS,
    REFERENCE,
    area,
    evidence,
    line,
    name_vertical_axis,
    new_chart,
)
from clause_review.ui.wording import group_text

_DOT_SIZE = 11


def calibration_chart(groups: Mapping[str, Sequence[ConfidenceGroup]]) -> go.Figure:
    """Return a line per result, with the share of right answers of each confidence group as a dot.

    `groups` has the groups for "Clause found" and for "No clause found". The area around a line is
    the 95% interval. On the diagonal, the confidence would be the chance of being right.
    """
    figure = new_chart(
        [
            go.Scatter(x=[0, 1], y=[0, 1], mode="lines", line=REFERENCE, hoverinfo="skip"),
            *(_interval(name, found) for name, found in groups.items()),
            *(_shares(name, found) for name, found in groups.items()),
        ]
    )
    axis = {"tickvals": [0, 0.25, 0.5, 0.75, 1], "tickformat": ".0%"}
    figure.update_layout(hovermode="closest", margin={"t": 36, "r": 18})
    figure.update_xaxes(axis, title="Confidence", range=[0, 1.01], showgrid=False)
    # The horizontal axis already says 0% in the same corner.
    figure.update_yaxes(axis, tickvals=[0.25, 0.5, 0.75, 1], range=[0, 1.01], ticklabelstandoff=8)
    name_vertical_axis(figure, "Share of right answers")
    return figure


def _middle(group: ConfidenceGroup) -> float:
    return (group.lowest + group.highest) / 2


def _interval(name: str, groups: Sequence[ConfidenceGroup]) -> go.Scatter:
    """Return the area from the lower ends, and back along the upper ends."""
    there = [(_middle(group), group.interval[0]) for group in groups]
    back = [(_middle(group), group.interval[1]) for group in reversed(groups)]
    return go.Scatter(
        area(name),
        name=f"{name}: 95% interval",
        x=[x for x, _ in there + back],
        y=[y for _, y in there + back],
        mode="lines",
        fill="toself",
        hoverinfo="skip",
    )


def _shares(name: str, groups: Sequence[ConfidenceGroup]) -> go.Scatter:
    return go.Scatter(
        name=name,
        x=[_middle(group) for group in groups],
        y=[group.share_right for group in groups],
        mode="lines+markers",
        line=line(name),
        marker=evidence({**DOTS[name], "size": _DOT_SIZE}, [group.is_small for group in groups]),
        # Dots at 100% are on the edge.
        cliponaxis=False,
        text=[_details(name, group) for group in groups],
        hovertemplate="%{text}<extra></extra>",
    )


def _details(name: str, group: ConfidenceGroup) -> str:
    low, high = group.interval
    return (
        f"<b>{group.right} of {group.answers} right ({group.share_right:.0%})</b><br>{name}<br>"
        f"Confidence {group_text(group.lowest, group.highest)}<br>"
        f"95% interval: {low:.0%} to {high:.0%}"
    )
