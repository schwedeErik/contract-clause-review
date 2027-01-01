"""The chart of the answers that deserve a closer look, by clause type."""

from collections import Counter
from collections.abc import Mapping, Sequence

import plotly.graph_objects as go

from clause_review.domain.answers import Answer
from clause_review.domain.triage import count_by_clause_type, median_confidences
from clause_review.ui.chart_template import (
    BARS,
    TRACK,
    UNSEEN,
    name_column,
    name_rows,
    new_chart,
)
from clause_review.ui.filters import Filters, Result, review_link
from clause_review.ui.wording import NOT_FOUND, UNCERTAIN

# Where the bars are in the row of a clause type, below its name.
_TOP, _HEIGHT = 0.06, 0.22


def attention_chart(answers: Sequence[Answer]) -> go.Figure:
    """Return two columns of bars: answers that found nothing, and uncertain ones.

    The track of a bar stands for all answers of the clause type. The clause type whose passages
    have the lowest median confidence is on top. The custom data of each row is the link to its
    answers.
    """
    order = list(median_confidences(answers))
    answered = Counter(answer.clause_type for answer in answers)
    totals = {name: answered[name] for name in order}
    counts = count_by_clause_type(answers)
    not_found = {name: counts[name].not_found for name in order}
    uncertain = {name: counts[name].uncertain for name in order}
    # Room for the number behind the track.
    end = 1.16 * max(totals.values(), default=1)
    figure = new_chart(
        [
            *_column(NOT_FOUND, not_found, totals, Result.NOT_FOUND, axis="x", end=end),
            *_column(UNCERTAIN, uncertain, totals, Result.UNCERTAIN, axis="x2", end=end),
        ]
    )
    figure.update_layout(
        barmode="overlay",
        hovermode="closest",
        xaxis={"domain": [0, 0.48], "range": [0, end], "visible": False},
        xaxis2={"domain": [0.52, 1], "range": [0, end], "visible": False},
        margin={"t": 32},
    )
    figure.update_yaxes(categoryorder="array", categoryarray=order, range=[len(order) - 0.65, -0.4])
    name_rows(figure, dict(zip(order, range(len(order)), strict=True)))
    name_column(figure, NOT_FOUND, "x")
    name_column(figure, UNCERTAIN, "x2")
    return figure


def _column(
    name: str,
    counts: Mapping[str, int],
    totals: Mapping[str, int],
    result: Result,
    *,
    axis: str,
    end: float,
) -> list[go.Bar]:
    """Return the tracks, the bars on them, and one unseen bar per row that takes the click."""
    row = {"y": list(counts), "orientation": "h", "xaxis": axis}
    # Plotly rounds only the longest bar of a row, except for bars with a base of their own.
    bar = {**row, "base": 0, "offset": _TOP, "width": _HEIGHT, "hoverinfo": "skip"}
    return [
        go.Bar(
            bar,
            x=list(totals.values()),
            marker=TRACK,
            text=[f"<b>{number}</b>" for number in counts.values()],
            textposition="outside",
            # Otherwise the numbers shrink to the height of the bar.
            constraintext="none",
            cliponaxis=False,
        ),
        go.Bar(bar, name=name, x=list(counts.values()), marker=BARS[name]),
        go.Bar(
            row,
            x=[end] * len(counts),
            offset=-0.45,
            width=0.9,
            marker=UNSEEN,
            customdata=[
                review_link(Filters(clause_type=clause_type, result=result)) if number else None
                for clause_type, number in counts.items()
            ],
            text=[
                f"<b>{name}: {number} of {totals[clause_type]}</b>"
                + ("<br>Click to open them" if number else "")
                for clause_type, number in counts.items()
            ],
            textposition="none",
            hovertemplate="%{text}<extra></extra>",
        ),
    ]
