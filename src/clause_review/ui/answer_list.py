"""The list of all answers with its filters."""

from collections.abc import Mapping, Sequence
from typing import TypedDict

from dash import dcc, html
from dash.development.base_component import Component
from dash_ag_grid import AgGrid

from clause_review.domain.answers import Answer
from clause_review.domain.scoring import Outcome, Question, question_of
from clause_review.domain.triage import UNCERTAIN_BELOW
from clause_review.ui.filters import Result, compared_result
from clause_review.ui.wording import (
    FALSE_FIND,
    MISSED_CLAUSE,
    NOT_FOUND,
    RIGHT,
    UNCERTAIN,
    WRONG_PASSAGE,
    confidence_text,
)
from contract_viewer import DecisionProgress

ANSWER_LIST_ID = "answer-list"
ANSWER_COUNT_ID = "answer-count"
DECISION_PROGRESS_ID = "decision-progress"
CLAUSE_TYPE_FILTER_ID = "clause-type-filter"
CONTRACT_FILTER_ID = "contract-filter"
RESULT_FILTER_ID = "result-filter"
CLEAR_FILTERS_ID = "clear-filters"
UP_TO_ID = "up-to"

# More than a wide screen shows in one line. The contract viewer has the whole passage.
_LONGEST_PREVIEW = 120


class AnswerRow(TypedDict):
    """One row of the answer list, as the browser sends it back.

    `viewer/src/ClauseCell.tsx` reads some of the fields.
    """

    answer_id: str
    contract_id: str
    clause_type: str
    answer: str
    confidence: float
    confidence_text: str
    contract: str
    compared: str


def answer_row(answer: Answer, outcome: Outcome) -> AnswerRow:
    """Return the list row for an answer, with only the start of a long passage."""
    return AnswerRow(
        answer_id=answer.answer_id,
        contract_id=answer.contract_id,
        clause_type=answer.clause_type,
        answer=NOT_FOUND if answer.passage is None else _preview(answer.passage.text),
        confidence=answer.confidence,
        confidence_text=confidence_text(answer.confidence),
        contract=answer.contract_title,
        compared=compared_result(outcome),
    )


def answer_list(answers: Sequence[Answer], outcomes: Mapping[Question, Outcome]) -> list[Component]:
    """Return the progress, the filters and the list of answers, lowest confidence first."""
    contracts = {answer.contract_id: answer.contract_title for answer in answers}
    return [
        DecisionProgress(
            id=DECISION_PROGRESS_ID, answerIds=[answer.answer_id for answer in answers]
        ),
        html.Div(
            [
                _filter(
                    CLAUSE_TYPE_FILTER_ID,
                    "Clause",
                    {name: name for name in {answer.clause_type for answer in answers}},
                ),
                _filter(CONTRACT_FILTER_ID, "Contract", contracts),
                _filter(
                    RESULT_FILTER_ID,
                    "Result",
                    {
                        Result.NOT_FOUND.value: NOT_FOUND,
                        Result.UNCERTAIN.value: f"{UNCERTAIN}, below {UNCERTAIN_BELOW:.0%}",
                        Result.RIGHT.value: RIGHT,
                        Result.FALSE_FIND.value: FALSE_FIND,
                        Result.WRONG_PASSAGE.value: WRONG_PASSAGE,
                        Result.MISSED_CLAUSE.value: MISSED_CLAUSE,
                    },
                ),
            ],
            className="filters",
        ),
        html.Div(
            [
                html.P(count_text(len(answers), len(answers)), id=ANSWER_COUNT_ID, role="status"),
                html.Button("Clear filters", id=CLEAR_FILTERS_ID, type="button"),
            ],
            className="list-status",
        ),
        # The review planner narrows the list to the answers up to this confidence.
        dcc.Store(id=UP_TO_ID),
        html.Div(_grid(answers, outcomes), className="answer-list"),
    ]


def count_text(shown: int, total: int, least_confident: bool = False) -> str:
    """Return the sentence that says how many answers pass the filters.

    `least_confident` says that the list has a limit that no field shows.
    """
    text = f"{total} answers" if shown == total else f"{shown} of {total} answers"
    return f"{text}, the least confident ones" if least_confident else text


def _preview(text: str) -> str:
    words = " ".join(text.split())
    return words if len(words) <= _LONGEST_PREVIEW else f"{words[:_LONGEST_PREVIEW]}…"


def _filter(component_id: str, name: str, options: dict[str, str]) -> Component:
    """Return a labelled choice. `options` maps each value to what the page calls it."""
    return html.Div(
        [
            html.Label(name, htmlFor=component_id),
            dcc.Dropdown(
                id=component_id,
                options=[
                    {"value": value, "label": label}
                    for value, label in sorted(options.items(), key=lambda item: item[1].casefold())
                ],
                # Screen readers read this and not the label, so it also names the choice.
                placeholder=f"All {name.lower()}s",
            ),
        ]
    )


def _grid(answers: Sequence[Answer], outcomes: Mapping[Question, Outcome]) -> Component:
    grid: Component = AgGrid(
        id=ANSWER_LIST_ID,
        rowData=[answer_row(answer, outcomes[question_of(answer)]) for answer in answers],
        getRowId="params.data.answer_id",
        defaultColDef={"suppressHeaderFilterButton": True, "suppressHeaderMenuButton": True},
        columnDefs=[
            {
                "field": "clause_type",
                "headerName": "Clause",
                "filter": "agTextColumnFilter",
                # From viewer/src/ClauseCell.tsx. It adds the visitor's decision, which is not in
                # the row because Dash sends selected rows to the server.
                "cellRenderer": "ClauseCell",
                "flex": 2,
                "minWidth": 106,
                "wrapText": True,
                "autoHeight": True,
                "cellStyle": {"lineHeight": 1.4, "paddingBlock": "0.6rem"},
            },
            {
                "field": "answer",
                "headerName": "Model's answer",
                "filter": "agTextColumnFilter",
                "flex": 3,
                "minWidth": 85,
            },
            {
                "field": "confidence",
                "headerName": "Confidence",
                "filter": "agNumberColumnFilter",
                "width": 122,
                "resizable": False,
                "sort": "asc",
                "valueFormatter": {"function": "params.data.confidence_text"},
            },
            {"field": "contract", "headerName": "Contract", "flex": 2, "minWidth": 130},
            # Two contracts could have the same title, so the filter needs the id.
            {"field": "contract_id", "filter": "agTextColumnFilter", "hide": True},
            {"field": "compared", "filter": "agTextColumnFilter", "hide": True},
        ],
        dashGridOptions={
            "rowSelection": {
                "mode": "singleRow",
                "checkboxes": False,
                "enableClickSelection": True,
            },
            # Narrower than usual, so a small screen has room for three columns. The colours are in
            # assets/style.css, because they change with the mode.
            "theme": {"function": "themeQuartz.withParams({cellHorizontalPadding: 10})"},
            # The arrow keys move between the cells. Tab leaves the list and goes on to the buttons
            # and the contract.
            "tabToNextCell": {"function": "false"},
        },
        style={"height": "100%"},
    )
    return grid
