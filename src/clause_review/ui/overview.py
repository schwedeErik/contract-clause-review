"""The overview page: where the model finds nothing or is uncertain, and how often it is right."""

from collections.abc import Mapping, Sequence

from dash import dcc, html
from dash.development.base_component import Component

from clause_review.domain.answers import Answer
from clause_review.domain.calibration import SMALL_GROUP, ConfidenceGroup, group_by_confidence
from clause_review.domain.scoring import Outcome, Question, tally
from clause_review.domain.triage import UNCERTAIN_BELOW, count_by_clause_type
from clause_review.ui.calibration_chart import calibration_chart
from clause_review.ui.chart import (
    attention_chart,
    clause_types_by_confidence,
    confidence_chart,
)
from clause_review.ui.filters import Result, review_link
from clause_review.ui.mode import chart_in_both_modes
from clause_review.ui.wording import FOUND, NOT_FOUND, UNCERTAIN, group_text

ATTENTION_CHART_ID = "attention-chart"
_CALIBRATION_CHART_ID = "calibration-chart"
_CONFIDENCE_CHART_ID = "confidence-chart"
CHART_IDS = (ATTENTION_CHART_ID, _CALIBRATION_CHART_ID, _CONFIDENCE_CHART_ID)

_CHART_HEIGHT = "31rem"


def overview(answers: Sequence[Answer], outcomes: Mapping[Question, Outcome]) -> list[Component]:
    """Return the panels of the overview page. `outcomes` says which answers are right."""
    return [
        html.Section(_result(outcomes), className="result"),
        html.Section(_attention(answers), className="panel"),
        html.Section(_calibration(answers, outcomes), className="panel"),
        html.Section(_confidence(answers), className="panel wide"),
    ]


def _result(outcomes: Mapping[Question, Outcome]) -> list[Component]:
    """Return how often the model is right, as a sentence and as one bar with all answers."""
    counted = tally(outcomes.values())
    clause_types = {question.clause_type for question in outcomes}
    contracts = {question.contract_id for question in outcomes}
    parts = {
        "right": (counted.answers - counted.errors, "right"),
        "false-find": (counted.counts[Outcome.FALSE_FIND], "found a clause that is not there"),
        "wrong-passage": (counted.counts[Outcome.WRONG_PASSAGE], "marked the wrong passage"),
        "missed-clause": (counted.counts[Outcome.MISSED_CLAUSE], "missed a clause"),
    }
    return [
        html.H2(f"The model is right in {parts['right'][0]} of {counted.answers} answers"),
        html.P(
            f"It looked for {len(clause_types)} clause types in {len(contracts)} real, public "
            "contracts. Legal experts marked the same contracts, so each answer can be compared "
            "with theirs."
        ),
        # The list below says the same in words.
        html.Div(
            [
                html.Div(className=f"part {name}", style={"flexGrow": number})
                for name, (number, _) in parts.items()
                if number
            ],
            className="parts",
        ),
        html.Ul(
            [
                html.Li([html.Span(className=f"part {name}"), html.Strong(number), f" {text}"])
                for name, (number, text) in parts.items()
            ]
        ),
    ]


def _attention(answers: Sequence[Answer]) -> list[Component]:
    return [
        html.H2("Missing and uncertain answers"),
        html.P(
            f"An answer is uncertain if its confidence is below {UNCERTAIN_BELOW:.0%}: then all "
            "other candidates in the contract together weigh more than the chosen one. "
            "“No clause found” can be right, because many contracts do not have every clause."
        ),
        html.P("Select a bar, or a number in the table, to open these answers."),
        chart_in_both_modes(attention_chart(answers), ATTENTION_CHART_ID, _CHART_HEIGHT),
        _as_table(_table(answers)),
    ]


def _as_table(*content: Component) -> Component:
    """Return the numbers of a chart, closed at first."""
    return html.Details([html.Summary("Show as a table"), *content])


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


def _calibration(
    answers: Sequence[Answer], outcomes: Mapping[Question, Outcome]
) -> list[Component]:
    def groups(found: bool) -> list[ConfidenceGroup]:
        return group_by_confidence(
            (answer.confidence, outcomes[Question(answer.contract_id, answer.clause_type)].is_right)
            for answer in answers
            if (answer.passage is not None) is found
        )

    by_result = {FOUND: groups(found=True), NOT_FOUND: groups(found=False)}
    return [
        html.H2("Confidence and right answers"),
        html.P(
            "A dot is the share of right answers in a group with similar confidence, and its line "
            "is the 95% interval: where the share may plausibly lie."
        ),
        html.P(
            "If the confidence were the chance of being right, the dots would lie on the grey bars."
        ),
        chart_in_both_modes(calibration_chart(by_result), _CALIBRATION_CHART_ID, _CHART_HEIGHT),
        _as_table(
            _calibration_table(by_result),
            html.P(f"* Fewer than {SMALL_GROUP} answers, so the share is weak evidence."),
        ),
    ]


def _calibration_table(by_result: Mapping[str, Sequence[ConfidenceGroup]]) -> Component:
    """Return the numbers of the chart as text."""
    cells = {
        (name, group.lowest, group.highest): _share_text(group.right, group.answers)
        + ("*" if group.is_small else "")
        for name, groups in by_result.items()
        for group in groups
    }
    limits = sorted({(lowest, highest) for _, lowest, highest in cells})
    rows = [
        (group_text(*limit), *(cells.get((name, *limit), "none") for name in by_result))
        for limit in limits
    ]
    total = [
        _share_text(sum(group.right for group in groups), sum(group.answers for group in groups))
        for groups in by_result.values()
    ]
    head = [html.Th(name, scope="col") for name in ("Confidence", *by_result)]
    return html.Table(
        [
            html.Caption("Right answers in each group"),
            html.Thead(html.Tr(head)),
            html.Tbody(
                [
                    html.Tr([html.Th(name, scope="row"), *(html.Td(text) for text in texts)])
                    for name, *texts in [*rows, ("All", *total)]
                ]
            ),
        ]
    )


def _share_text(right: int, answers: int) -> str:
    return f"{right} of {answers} ({right / answers:.0%})" if answers else "none"


def _confidence(answers: Sequence[Answer]) -> list[Component]:
    return [
        html.H2("Confidence by clause type"),
        html.P(
            "Each mark is one answer. The confidence says how clearly the answer beat the other "
            "candidates in the same contract. It is not the chance that the answer is right. "
            "On top are the clauses whose passages have the lowest median confidence."
        ),
        chart_in_both_modes(confidence_chart(answers), _CONFIDENCE_CHART_ID, _CHART_HEIGHT),
    ]
