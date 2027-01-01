"""The overview page: where the model finds nothing or is uncertain, and how often it is right."""

from collections import defaultdict
from collections.abc import Mapping, Sequence
from statistics import median

from dash import dcc, html
from dash.development.base_component import Component

from clause_review.domain.answers import Answer
from clause_review.domain.calibration import SMALL_GROUP, ConfidenceGroup, group_by_confidence
from clause_review.domain.scoring import Outcome, Question, question_of, tally
from clause_review.domain.triage import UNCERTAIN_BELOW, count_by_clause_type, median_confidences
from clause_review.ui.attention_chart import attention_chart
from clause_review.ui.calibration_chart import calibration_chart
from clause_review.ui.confidence_chart import confidence_chart
from clause_review.ui.filters import REVIEW_PATH, Filters, Result, review_link
from clause_review.ui.mode import chart_in_both_modes, light_figure
from clause_review.ui.planner_chart import planner_chart
from clause_review.ui.wording import FOUND, NOT_FOUND, UNCERTAIN, confidence_text, group_text
from contract_viewer import ReviewPlanner

_ATTENTION_CHART_ID = "attention-chart"
_CALIBRATION_CHART_ID = "calibration-chart"
_CONFIDENCE_CHART_ID = "confidence-chart"
PLANNER_ID = "review-planner"
CHART_IDS = (_ATTENTION_CHART_ID, _CALIBRATION_CHART_ID, _CONFIDENCE_CHART_ID, PLANNER_ID)
# The custom data of their marks is the link to the answers.
CHARTS_WITH_LINKS = (_ATTENTION_CHART_ID, _CONFIDENCE_CHART_ID)

_HALF_WIDTH_CHART = "31rem"
_FULL_WIDTH_CHART = "38rem"


def overview(answers: Sequence[Answer], outcomes: Mapping[Question, Outcome]) -> list[Component]:
    """Return the panels of the overview page. `outcomes` says which answers are right."""
    return [
        html.Section(_result(outcomes), className="result"),
        html.Section(_planner(answers, outcomes), className="panel wide"),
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
        Result.RIGHT: (counted.answers - counted.errors, "right"),
        Result.FALSE_FIND: (counted.counts[Outcome.FALSE_FIND], "found a clause that is not there"),
        Result.WRONG_PASSAGE: (counted.counts[Outcome.WRONG_PASSAGE], "marked the wrong passage"),
        Result.MISSED_CLAUSE: (counted.counts[Outcome.MISSED_CLAUSE], "missed a clause"),
    }
    return [
        html.H2(f"The model is right in {parts[Result.RIGHT][0]} of {counted.answers} answers"),
        html.P(
            f"It looked for {len(clause_types)} clause types in {len(contracts)} real, public "
            "contracts. Legal experts marked the same contracts, so each answer can be compared "
            "with theirs."
        ),
        # The list below says the same in words.
        html.Div(
            [
                html.Div(className=f"part {result}", style={"flexGrow": number})
                for result, (number, _) in parts.items()
                if number
            ],
            className="parts",
        ),
        html.Ul(
            [
                html.Li([html.Span(className=f"part {result}"), _count_link(result, number, text)])
                for result, (number, text) in parts.items()
            ]
        ),
    ]


def _count_link(result: Result, number: int, text: str) -> Component:
    """Return the number of answers of one kind, as a link to them if there are any."""
    words: list[Component | str] = [html.Strong(number), f" {text}"]
    return dcc.Link(words, href=review_link(Filters(result=result))) if number else html.Span(words)


def _planner(answers: Sequence[Answer], outcomes: Mapping[Question, Outcome]) -> list[Component]:
    """Return the panel that says how many errors a person finds who checks some answers."""
    confidences: defaultdict[tuple[str, bool], list[float]] = defaultdict(list)
    for answer in answers:
        is_right = outcomes[question_of(answer)].is_right
        confidences[answer.clause_type, is_right].append(answer.confidence)
    clauses = [
        ReviewPlanner.Clauses(
            name=name, right=confidences[name, True], wrong=confidences[name, False]
        )
        for name in sorted({answer.clause_type for answer in answers})
    ]
    return [
        ReviewPlanner(id=PLANNER_ID, clauses=clauses, reviewPath=REVIEW_PATH),
        light_figure(planner_chart(), PLANNER_ID),
    ]


def _attention(answers: Sequence[Answer]) -> list[Component]:
    return [
        html.H2("Missing and uncertain answers"),
        html.P(
            f"An answer is uncertain if its confidence is below {UNCERTAIN_BELOW:.0%}: then all "
            "other candidates in the contract together weigh more than the chosen one. "
            "“No clause found” can be right, because many contracts do not have every clause."
        ),
        html.P(
            "The track behind a bar stands for all contracts. A click on a bar, or on a number in "
            "the table, opens these answers."
        ),
        chart_in_both_modes(attention_chart(answers), _ATTENTION_CHART_ID, _HALF_WIDTH_CHART),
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
        for name in median_confidences(answers)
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
                    dcc.Link(
                        str(number),
                        href=review_link(Filters(clause_type=clause_type, result=result)),
                    )
                    if number
                    else "0"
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
            (answer.confidence, outcomes[question_of(answer)].is_right)
            for answer in answers
            if (answer.passage is not None) is found
        )

    by_result = {FOUND: groups(found=True), NOT_FOUND: groups(found=False)}
    return [
        html.H2("Confidence and right answers"),
        html.P(
            "A dot is the share of right answers in a group with similar confidence. The area "
            "around the line is the 95% interval: where the share may plausibly lie."
        ),
        _legend(
            {
                "circle found": FOUND,
                "diamond not-found": NOT_FOUND,
                "circle few": f"Fewer than {SMALL_GROUP} answers",
                "dashes": "If confidence were the chance of being right",
            }
        ),
        chart_in_both_modes(calibration_chart(by_result), _CALIBRATION_CHART_ID, _HALF_WIDTH_CHART),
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
    return _text_table(
        "Right answers in each group", ("Confidence", *by_result), [*rows, ("All", *total)]
    )


def _share_text(right: int, answers: int) -> str:
    return f"{right} of {answers} ({right / answers:.0%})" if answers else "none"


def _confidence(answers: Sequence[Answer]) -> list[Component]:
    return [
        html.H2("Confidence by clause type"),
        html.P(
            "Each dot is one answer, and a click opens it with its passage. "
            "The confidence says how clearly the answer beat the other "
            "candidates in the same contract. It is not the chance that the answer is right. "
            "On top are the clauses whose passages have the lowest median confidence. In the "
            f"left part of each track, below {UNCERTAIN_BELOW:.0%}, an answer is uncertain."
        ),
        _legend(
            {
                "circle found": FOUND,
                "diamond not-found": NOT_FOUND,
                "upright": "Median of the clauses found",
            }
        ),
        chart_in_both_modes(confidence_chart(answers), _CONFIDENCE_CHART_ID, _FULL_WIDTH_CHART),
        _as_table(_confidence_table(answers)),
    ]


def _confidence_table(answers: Sequence[Answer]) -> Component:
    """Return the number of answers and their median confidence, for each dot lane of the chart."""
    lanes: defaultdict[tuple[str, bool], list[float]] = defaultdict(list)
    for answer in answers:
        lanes[answer.clause_type, answer.passage is not None].append(answer.confidence)
    rows = [
        (name, *(_median_text(lanes[name, found]) for found in (True, False)))
        for name in median_confidences(answers)
    ]
    return _text_table("Answers and their median confidence", ("Clause", FOUND, NOT_FOUND), rows)


def _median_text(confidences: Sequence[float]) -> str:
    if not confidences:
        return "none"
    return f"{len(confidences)}, median {confidence_text(median(confidences))}"


def _legend(signs: Mapping[str, str]) -> Component:
    """Return the words for the signs of a chart. The classes of a sign are in assets/style.css."""
    return html.Ul(
        [html.Li([html.Span(className=f"sign {sign}"), text]) for sign, text in signs.items()],
        className="legend",
    )


def _text_table(caption: str, head: Sequence[str], rows: Sequence[Sequence[str]]) -> Component:
    return html.Table(
        [
            html.Caption(caption),
            html.Thead(html.Tr([html.Th(name, scope="col") for name in head])),
            html.Tbody(
                [
                    html.Tr([html.Th(name, scope="row"), *(html.Td(text) for text in texts)])
                    for name, *texts in rows
                ]
            ),
        ]
    )
