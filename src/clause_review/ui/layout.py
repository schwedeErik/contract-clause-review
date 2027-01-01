"""The parts of the page. They only turn data into components."""

from collections.abc import Sequence

from dash import dcc, html
from dash.development.base_component import Component

from clause_review.domain.answers import Answer
from clause_review.ui.answer_list import ANSWER_LIST_ID, answer_list
from clause_review.ui.chart import confidence_chart
from contract_viewer import ContractViewer, DecisionBar

PASSAGE_PANEL_ID = "passage-panel"
PASSAGE_HEADING_ID = "passage-heading"
PASSAGE_DETAIL_ID = "passage-detail"
VIEWER_ID = "contract-viewer"
DECISION_BAR_ID = "decision-bar"
SHOWN_CONTRACT_ID = "shown-contract"

NO_SELECTION_HEADING = "Source passage"
NO_SELECTION_DETAIL = "Select an answer to see where it comes from."


def page(answers: Sequence[Answer]) -> Component:
    """Return the whole page. It contains no contract text."""
    return html.Div(
        className="page",
        children=[
            _header(),
            html.Main(
                [
                    html.Div(
                        [
                            html.Section(_chart(answers), className="panel"),
                            html.Section(
                                [html.H2("Answers"), *answer_list(answers)], className="panel"
                            ),
                        ],
                        className="column",
                    ),
                    html.Section(_passage(), id=PASSAGE_PANEL_ID, className="panel passage"),
                ]
            ),
        ],
    )


def _header() -> Component:
    return html.Header(
        [
            html.H1("Contract clause review"),
            html.P("Check what a model found in a contract, and where it found it."),
            html.P(
                [
                    "These are real, public contracts from ",
                    html.A("CUAD", href="https://www.atticusprojectai.org/cuad"),
                    " by The Atticus Project. The answers come from a ",
                    html.A("published model", href="https://zenodo.org/records/4599830"),
                    " by the same authors. They can be wrong, and nobody has corrected them. "
                    "Contracts and model: ",
                    html.A("CC BY 4.0", href="https://creativecommons.org/licenses/by/4.0/"),
                    ".",
                ],
                className="notice",
            ),
        ]
    )


def _chart(answers: Sequence[Answer]) -> list[Component]:
    return [
        html.H2("Confidence by clause type"),
        html.P(
            "Each mark is one answer. The confidence says how clearly the answer beat the other "
            "candidates in the same contract. It is not the chance that the answer is right. "
            "On top are the clauses whose passages have the lowest median confidence."
        ),
        dcc.Graph(
            figure=confidence_chart(answers),
            responsive=True,
            config={"displayModeBar": False},
            # Plotly takes the height from here, a class comes too late.
            style={"height": "23rem"},
        ),
    ]


def _passage() -> list[Component]:
    """Return the panel for the selected answer. The callback fills it part by part.

    The store remembers which contract the viewer has, so its text is not sent again.
    """
    return [
        html.H2(NO_SELECTION_HEADING, id=PASSAGE_HEADING_ID),
        html.P(NO_SELECTION_DETAIL, id=PASSAGE_DETAIL_ID),
        ContractViewer(id=VIEWER_ID),
        # Below the contract, so one step with the tab key still leads from the list to the contract.
        DecisionBar(id=DECISION_BAR_ID, listId=ANSWER_LIST_ID, panelId=PASSAGE_PANEL_ID),
        dcc.Store(id=SHOWN_CONTRACT_ID),
    ]
