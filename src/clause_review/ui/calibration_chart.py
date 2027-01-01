"""The chart that compares the confidence with the share of right answers."""

from collections.abc import Mapping, Sequence
from typing import Any

import plotly.graph_objects as go

from clause_review.domain.calibration import SMALL_GROUP, ConfidenceGroup
from clause_review.ui.chart_template import DOTS, FEW_ANSWERS, REFERENCE, hollow, new_chart
from clause_review.ui.wording import FOUND, NOT_FOUND, group_text

# The two results have a lane each in the row of a group.
_LANES = {FOUND: -0.17, NOT_FOUND: 0.17}
_DOT_SIZE = 10


def calibration_chart(groups: Mapping[str, Sequence[ConfidenceGroup]]) -> go.Figure:
    """Return a row per confidence group, with the share of right answers as a dot.

    `groups` has the groups for "Clause found" and for "No clause found". A bar behind the dots
    shows where they would be if the confidence were the chance of being right.
    """
    rows = sorted({(group.lowest, group.highest) for found in groups.values() for group in found})
    figure = new_chart(
        [
            _reference(rows),
            *(_legend_entry(name, DOTS[name]) for name in groups),
            _legend_entry(f"Fewer than {SMALL_GROUP} answers", FEW_ANSWERS),
            *(_shares(name, found, rows) for name, found in groups.items()),
        ]
    )
    figure.update_xaxes(title="Share of right answers", range=[-0.02, 1.02], tickformat=".0%")
    figure.update_yaxes(
        title="Confidence",
        range=[len(rows) - 0.4, -0.6],
        tickvals=list(range(len(rows))),
        ticktext=[group_text(*row) for row in rows],
        showgrid=False,
    )
    return figure


def _reference(rows: Sequence[tuple[float, float]]) -> go.Bar:
    return go.Bar(
        name="If confidence were the chance of being right",
        orientation="h",
        base=[lowest for lowest, _ in rows],
        x=[highest - lowest for lowest, highest in rows],
        y=list(range(len(rows))),
        width=0.8,
        marker=REFERENCE,
        hoverinfo="skip",
    )


def _legend_entry(name: str, dot: dict[str, Any]) -> go.Scatter:
    """Return a trace without data. Without it, the legend would show the first dot of a result."""
    marker = {**dot, "size": _DOT_SIZE}
    return go.Scatter(name=name, x=[None], y=[None], mode="markers", marker=marker)


def _shares(
    name: str, groups: Sequence[ConfidenceGroup], rows: Sequence[tuple[float, float]]
) -> go.Scatter:
    dot = {**DOTS[name], "size": _DOT_SIZE}
    symbols = [hollow(dot)["symbol"] if group.is_small else dot["symbol"] for group in groups]
    return go.Scatter(
        name=name,
        x=[group.share_right for group in groups],
        y=[rows.index((group.lowest, group.highest)) + _LANES[name] for group in groups],
        mode="markers",
        marker={**dot, "symbol": symbols},
        showlegend=False,
        # Dots at 100% are on the edge.
        cliponaxis=False,
        error_x={
            "type": "data",
            "symmetric": False,
            "array": [group.interval[1] - group.share_right for group in groups],
            "arrayminus": [group.share_right - group.interval[0] for group in groups],
            "thickness": 1.5,
            "width": 3,
        },
        text=[_details(group) for group in groups],
        hovertemplate="%{text}",
    )


def _details(group: ConfidenceGroup) -> str:
    low, high = group.interval
    return (
        f"Confidence {group_text(group.lowest, group.highest)}<br>"
        f"{group.right} of {group.answers} right ({group.share_right:.0%})<br>"
        f"95% interval: {low:.0%} to {high:.0%}"
    )
