"""The two charts of the overview page that compare the clause types."""

from collections import defaultdict
from collections.abc import Sequence
from statistics import median

import plotly.graph_objects as go

from clause_review.domain.answers import Answer
from clause_review.domain.triage import count_by_clause_type
from clause_review.ui.chart_template import BARS, DOTS, INVISIBLE, new_chart
from clause_review.ui.filters import Result, review_link
from clause_review.ui.wording import FOUND, NOT_FOUND, UNCERTAIN, confidence_text

_LONGEST_LABEL = 20


def confidence_chart(answers: Sequence[Answer]) -> go.Figure:
    """Return one dot per answer, by clause type and confidence.

    The clause type whose passages have the lowest median confidence is on top. Found and not found
    have a lane each, because their confidences do not compare well.
    """
    figure = new_chart(
        [
            _dots(name, [answer for answer in answers if _result(answer) == name])
            for name in (FOUND, NOT_FOUND)
        ]
    )
    figure.update_layout(boxmode="group")
    figure.update_xaxes(
        title="Confidence",
        # A little more than 0 to 1, so the dots at the ends are not cut off.
        range=[-0.02, 1.02],
        tickformat=".0%",
    )
    _name_clause_types(figure, clause_types_by_confidence(answers))
    return figure


def attention_chart(answers: Sequence[Answer]) -> go.Figure:
    """Return two bars per clause type: answers that found nothing, and uncertain ones.

    The clause types are in the same order as in `confidence_chart`. The custom data of each bar is
    the link to its answers.
    """
    order = clause_types_by_confidence(answers)
    counts = count_by_clause_type(answers)
    figure = new_chart(
        [
            _bars(NOT_FOUND, {name: counts[name].not_found for name in order}, Result.NOT_FOUND),
            _bars(UNCERTAIN, {name: counts[name].uncertain for name in order}, Result.UNCERTAIN),
        ]
    )
    figure.update_layout(barmode="group", bargap=0.3, bargroupgap=0.1)
    figure.update_xaxes(title="Number of answers", rangemode="tozero")
    _name_clause_types(figure, order)
    return figure


def clause_types_by_confidence(answers: Sequence[Answer]) -> list[str]:
    """Return the clause types, the one whose passages have the lowest median confidence first.

    "No clause found" does not count, because its confidence and that of a passage do not compare
    well. Clause types without any passage come last.
    """
    confidences: defaultdict[str, list[float]] = defaultdict(list)
    for answer in answers:
        if answer.passage is not None:
            confidences[answer.clause_type].append(answer.confidence)
    found = sorted(confidences, key=lambda name: (median(confidences[name]), name))
    return [*found, *sorted({answer.clause_type for answer in answers} - set(found))]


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
        fillcolor=INVISIBLE,
        line={"color": INVISIBLE},
        marker=DOTS[name],
        hoveron="points",
        text=[confidence_text(answer.confidence) for answer in answers],
        hovertemplate="%{y}<br>%{text}",
    )


def _bars(name: str, counts: dict[str, int], result: Result) -> go.Bar:
    return go.Bar(
        name=name,
        x=list(counts.values()),
        y=list(counts),
        orientation="h",
        marker=BARS[name],
        text=list(counts.values()),
        textposition="outside",
        # Otherwise the numbers shrink to the height of the bar.
        constraintext="none",
        cliponaxis=False,
        customdata=[review_link(result, clause_type) for clause_type in counts],
        hovertemplate="%{y}<br>%{x} answers",
    )


def _name_clause_types(figure: go.Figure, order: Sequence[str]) -> None:
    """Put the clause types on the vertical axis, the first one on top."""
    figure.update_yaxes(
        categoryorder="array",
        categoryarray=order,
        autorange="reversed",
        tickvals=order,
        ticktext=[_wrap(clause_type) for clause_type in order],
    )


def _wrap(clause_type: str) -> str:
    """Break a long name at the space nearest to its middle. A small screen has no room for it."""
    spaces = [index for index, character in enumerate(clause_type) if character == " "]
    if len(clause_type) <= _LONGEST_LABEL or not spaces:
        return clause_type
    middle = min(spaces, key=lambda index: abs(index - len(clause_type) / 2))
    return f"{clause_type[:middle]}<br>{clause_type[middle + 1 :]}"
