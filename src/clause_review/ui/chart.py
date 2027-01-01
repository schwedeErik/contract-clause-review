"""The chart that shows for which clause types the model is unsure."""

from collections import defaultdict
from collections.abc import Sequence
from statistics import median

import plotly.graph_objects as go

from clause_review.domain.answers import Answer

FOUND = "Clause found"
NOT_FOUND = "No clause found"

_COLOURS = {FOUND: "#1f5fbf", NOT_FOUND: "#b45309"}
# The shape tells the two apart without the colour.
_SYMBOLS = {FOUND: "circle", NOT_FOUND: "diamond-open"}
_INVISIBLE = "rgba(0, 0, 0, 0)"
_LONGEST_LABEL = 20


def confidence_chart(answers: Sequence[Answer]) -> go.Figure:
    """Return one dot per answer, by clause type and confidence.

    The clause type with the lowest median confidence is on top. Found and not found have a lane
    each, because a low confidence means something else for each of them.
    """
    figure = go.Figure(
        [
            _dots(name, [answer for answer in answers if _result(answer) == name])
            for name in (FOUND, NOT_FOUND)
        ]
    )
    figure.update_layout(
        boxmode="group",
        dragmode=False,
        margin={"l": 8, "r": 8, "t": 8, "b": 8},
        font={"family": "system-ui, sans-serif", "color": "#1d2433"},
        plot_bgcolor="#ffffff",
        legend={
            "orientation": "h",
            "x": 0,
            "y": 1.02,
            "yanchor": "bottom",
            "itemclick": False,
            "itemdoubleclick": False,
        },
    )
    figure.update_xaxes(
        title="Confidence",
        # A little more than 0 to 1, so the dots at the ends are not cut off.
        range=[-0.02, 1.02],
        tickformat=".0%",
        gridcolor="#e3e7ee",
        zeroline=False,
        fixedrange=True,
    )
    order = clause_types_by_confidence(answers)
    figure.update_yaxes(
        categoryorder="array",
        categoryarray=order,
        autorange="reversed",
        tickvals=order,
        ticktext=[_wrap(clause_type) for clause_type in order],
        automargin=True,
        fixedrange=True,
    )
    return figure


def clause_types_by_confidence(answers: Sequence[Answer]) -> list[str]:
    """Return the clause types, the one with the lowest median confidence first."""
    confidences: defaultdict[str, list[float]] = defaultdict(list)
    for answer in answers:
        confidences[answer.clause_type].append(answer.confidence)
    return sorted(
        confidences, key=lambda clause_type: (median(confidences[clause_type]), clause_type)
    )


def _result(answer: Answer) -> str:
    return NOT_FOUND if answer.passage is None else FOUND


def _dots(name: str, answers: Sequence[Answer]) -> go.Box:
    """Return a box plot without the box: it spreads dots with the same confidence by itself."""
    return go.Box(
        name=name,
        x=[answer.confidence for answer in answers],
        y=[answer.clause_type for answer in answers],
        orientation="h",
        boxpoints="all",
        pointpos=0,
        jitter=0.7,
        fillcolor=_INVISIBLE,
        line={"color": _INVISIBLE},
        marker={
            "color": _COLOURS[name],
            "symbol": _SYMBOLS[name],
            "size": 6,
            "opacity": 0.6,
        },
        hoveron="points",
        hovertemplate="%{y}<br>%{x:.0%}",
    )


def _wrap(clause_type: str) -> str:
    """Break a long name at the space nearest to its middle. A small screen has no room for it."""
    spaces = [index for index, character in enumerate(clause_type) if character == " "]
    if len(clause_type) <= _LONGEST_LABEL or not spaces:
        return clause_type
    middle = min(spaces, key=lambda index: abs(index - len(clause_type) / 2))
    return f"{clause_type[:middle]}<br>{clause_type[middle + 1 :]}"
