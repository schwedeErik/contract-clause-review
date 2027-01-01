"""The parts of the page. They only turn data into components."""

from typing import TypedDict

from dash import html
from dash.development.base_component import Component
from dash_ag_grid import AgGrid

from clause_review.domain.answers import Answer, Contract
from contract_viewer import ContractViewer

ANSWER_LIST_ID = "answer-list"
PASSAGE_ID = "passage"
VIEWER_ID = "contract-viewer"

NOT_FOUND = "No clause found"

type Children = list[Component]


class AnswerRow(TypedDict):
    """One row of the answer list, as the browser sends it back."""

    answer_id: str
    clause_type: str
    answer: str
    confidence: float


def page(answers: list[Answer]) -> Component:
    """Return the whole page."""
    return html.Div(
        className="page",
        children=[
            html.Header(
                [
                    html.H1("Contract clause review"),
                    html.P("Check what a model found in a contract, and where it found it."),
                    html.P(
                        "Sample data: this contract and its answers are made up.",
                        className="notice",
                    ),
                ]
            ),
            html.Main(
                [
                    html.Section(
                        [html.H2("Answers"), _answer_list(answers)],
                        className="panel",
                    ),
                    html.Section(
                        passage_view(None, None),
                        id=PASSAGE_ID,
                        className="panel",
                    ),
                ]
            ),
        ],
    )


def passage_view(answer: Answer | None, contract: Contract | None) -> Children:
    """Return an answer's contract with the source passage marked, or a request to select one."""
    if answer is None or contract is None:
        return [html.H2("Source passage"), html.P("Select an answer to see where it comes from.")]
    passage = answer.passage
    return [
        html.H2(f"{answer.clause_type} in {contract.title}"),
        ContractViewer(
            id=VIEWER_ID,
            text=contract.text,
            start=None if passage is None else passage.start,
            end=None if passage is None else passage.end,
            quote=None if passage is None else passage.text,
            label=f"Text of {contract.title}",
        ),
    ]


def answer_row(answer: Answer) -> AnswerRow:
    """Return the list row for an answer."""
    return AnswerRow(
        answer_id=answer.answer_id,
        clause_type=answer.clause_type,
        answer=NOT_FOUND if answer.passage is None else answer.passage.text,
        confidence=answer.confidence,
    )


def _answer_list(answers: list[Answer]) -> Component:
    answer_list: Component = AgGrid(
        id=ANSWER_LIST_ID,
        rowData=[answer_row(answer) for answer in answers],
        getRowId="params.data.answer_id",
        columnDefs=[
            {
                "field": "clause_type",
                "headerName": "Clause",
                "flex": 2,
                "minWidth": 105,
                "wrapText": True,
                "autoHeight": True,
                "cellStyle": {"lineHeight": 1.4, "paddingBlock": "0.6rem"},
            },
            {"field": "answer", "headerName": "Model's answer", "flex": 3, "minWidth": 85},
            {
                "field": "confidence",
                "headerName": "Confidence",
                "width": 115,
                "resizable": False,
                "valueFormatter": {"function": "d3.format('.0%')(params.value)"},
            },
        ],
        dashGridOptions={
            "rowSelection": {
                "mode": "singleRow",
                "checkboxes": False,
                "enableClickSelection": True,
            },
            "domLayout": "autoHeight",
            # The arrow keys move between the cells. Tab leaves the list, so the contract is a
            # single step away.
            "tabToNextCell": {"function": "false"},
        },
        style={"height": None},
    )
    return answer_list
