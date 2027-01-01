"""The overview page: where the model finds nothing or is uncertain."""

from collections.abc import Sequence

from dash import dcc, html
from dash.development.base_component import Component

from clause_review.domain.answers import Answer
from clause_review.domain.triage import UNCERTAIN_BELOW, count_by_clause_type
from clause_review.ui.chart import (
    attention_chart,
    clause_types_by_confidence,
    confidence_chart,
)
from clause_review.ui.filters import Result, review_link
from clause_review.ui.wording import NOT_FOUND, UNCERTAIN

ATTENTION_CHART_ID = "attention-chart"


def overview(answers: Sequence[Answer]) -> list[Component]:
    """Return the panels of the overview page."""
    return [
        html.Section([*_attention(answers), _table(answers)], className="panel"),
        html.Section(_confidence(answers), className="panel"),
    ]


def _attention(answers: Sequence[Answer]) -> list[Component]:
    return [
        html.H2("Missing and uncertain answers"),
        html.P(
            f"An answer is uncertain if its confidence is below {UNCERTAIN_BELOW:.0%}: then all "
            "other candidates in the contract together weigh more than the chosen one. "
            "“No clause found” can be right, because many contracts do not have every clause."
        ),
        html.P("Select a bar, or a number in the table, to see these answers."),
        _graph(attention_chart(answers), ATTENTION_CHART_ID),
    ]


def _table(answers: Sequence[Answer]) -> Component:
    """Return the numbers of the chart as links, for the keyboard and for screen readers."""
    counts = count_by_clause_type(answers)
    rows = [
        _row(name, counts[name].not_found, counts[name].uncertain, clause_type=name)
        for name in clause_types_by_confidence(answers)
    ]
    total = _row(
        "All clauses",
        sum(count.not_found for count in counts.values()),
        sum(count.uncertain for count in counts.values()),
        clause_type=None,
    )
    head = html.Tr([html.Th(name, scope="col") for name in ("Clause", NOT_FOUND, UNCERTAIN)])
    return html.Table([html.Thead(head), html.Tbody([*rows, total])])


def _row(name: str, not_found: int, uncertain: int, clause_type: str | None) -> Component:
    numbers = ((Result.NOT_FOUND, not_found), (Result.UNCERTAIN, uncertain))
    return html.Tr(
        [
            html.Th(name, scope="row"),
            *(
                html.Td(
                    dcc.Link(str(number), href=review_link(result, clause_type)) if number else "0"
                )
                for result, number in numbers
            ),
        ]
    )


def _confidence(answers: Sequence[Answer]) -> list[Component]:
    return [
        html.H2("Confidence by clause type"),
        html.P(
            "Each mark is one answer. The confidence says how clearly the answer beat the other "
            "candidates in the same contract. It is not the chance that the answer is right. "
            "On top are the clauses whose passages have the lowest median confidence."
        ),
        _graph(confidence_chart(answers), "confidence-chart"),
    ]


def _graph(figure: object, component_id: str) -> Component:
    graph: Component = dcc.Graph(
        id=component_id,
        figure=figure,
        responsive=True,
        config={"displayModeBar": False},
        # Plotly takes the height from here, a class comes too late.
        style={"height": "25rem"},
    )
    return graph
