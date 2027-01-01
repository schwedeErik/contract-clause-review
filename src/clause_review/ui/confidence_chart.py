"""The chart with the confidence of every answer, by clause type."""

from collections.abc import Mapping, Sequence
from typing import Any

import plotly.graph_objects as go

from clause_review.domain.answers import Answer
from clause_review.domain.triage import UNCERTAIN_BELOW, median_confidences
from clause_review.ui.chart_template import (
    DOTS,
    MEDIAN,
    PALE_TRACK,
    TRACK,
    name_rows,
    name_values,
    new_chart,
)
from clause_review.ui.filters import Filters, review_link
from clause_review.ui.wording import FOUND, NOT_FOUND, confidence_text

# In the row of a clause type: first its name, then a track with a lane for each result.
_NAME = -0.22
_TRACK = (-0.17, 0.4)
_LANES = {FOUND: (-0.09, 0.15), NOT_FOUND: (0.24, 0.34)}
_RANGE = (-0.01, 1.01)  # A little more than 0 to 1, so the dots at the ends are not cut off.
# The golden ratio spreads any number of dots evenly, and neighbours never get the same height.
_GOLDEN = 0.618034


def confidence_chart(answers: Sequence[Answer]) -> go.Figure:
    """Return one dot per answer, by clause type and confidence.

    The clause type whose passages have the lowest median confidence is on top. Found and not found
    have a lane each, because their confidences do not compare well. The custom data of each dot is
    the link to its answer.
    """
    medians = median_confidences(answers)
    rows = {name: row for row, name in enumerate(medians)}
    figure = new_chart(
        [
            _track(TRACK, _RANGE[0], UNCERTAIN_BELOW, len(rows)),
            _track(PALE_TRACK, UNCERTAIN_BELOW, _RANGE[1], len(rows)),
            *(_dots(name, answers, rows) for name in _LANES),
            _medians(medians, rows),
        ]
    )
    # Plotly leaves out "100%" if half of it has no room.
    figure.update_layout(barmode="overlay", hovermode="closest", margin={"t": 18, "r": 16})
    figure.update_xaxes(
        range=_RANGE,
        tickvals=[0.25, 0.5, 0.75, 1],
        tickformat=".0%",
        title="Confidence",
        showgrid=False,
    )
    figure.update_yaxes(range=[len(rows) - 0.55, -0.55])
    name_rows(
        figure,
        heights={name: row + _NAME for name, row in rows.items()},
        values={name: _median_text(median) for name, median in medians.items()},
    )
    name_values(figure, "Median")
    return figure


def _track(look: dict[str, Any], start: float, end: float, rows: int) -> go.Bar:
    """Return a part of the track of each row. The one below 50% stands out."""
    return go.Bar(
        x=[end - start] * rows,
        base=start,
        y=list(range(rows)),
        orientation="h",
        offset=_TRACK[0],
        width=_TRACK[1] - _TRACK[0],
        marker=look,
        hoverinfo="skip",
    )


def _dots(name: str, answers: Sequence[Answer], rows: Mapping[str, int]) -> go.Scatter:
    shown = sorted(
        (answer for answer in answers if (answer.passage is not None) == (name == FOUND)),
        key=lambda answer: (rows[answer.clause_type], answer.confidence),
    )
    top, bottom = _LANES[name]
    return go.Scatter(
        name=name,
        # Rounded, because the browser has to load all digits.
        x=[round(answer.confidence, 4) for answer in shown],
        y=[
            round(rows[answer.clause_type] + top + (index * _GOLDEN % 1) * (bottom - top), 3)
            for index, answer in enumerate(shown)
        ],
        mode="markers",
        marker=DOTS[name],
        cliponaxis=False,
        customdata=[
            review_link(Filters(clause_type=answer.clause_type, contract_id=answer.contract_id))
            for answer in shown
        ],
        text=[confidence_text(answer.confidence) for answer in shown],
        hovertemplate=f"<b>Confidence %{{text}}</b><br>{name}<br>Click to open it<extra></extra>",
    )


def _medians(medians: Mapping[str, float | None], rows: Mapping[str, int]) -> go.Scatter:
    top, bottom = _LANES[FOUND]
    known = {name: value for name, value in medians.items() if value is not None}
    return go.Scatter(
        name="Median",
        x=list(known.values()),
        y=[rows[name] + (top + bottom) / 2 for name in known],
        mode="markers",
        marker=MEDIAN,
        cliponaxis=False,
        hoverinfo="skip",
    )


def _median_text(median: float | None) -> str:
    return "none" if median is None else confidence_text(median)
