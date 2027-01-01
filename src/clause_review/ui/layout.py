"""The parts of the page. They only turn data into components."""

from collections.abc import Mapping, Sequence

from dash import dcc, html
from dash.development.base_component import Component

from clause_review.data.repository import Source
from clause_review.domain.answers import Answer
from clause_review.domain.scoring import Outcome, Question
from clause_review.ui.answer_list import ANSWER_LIST_ID, answer_list
from clause_review.ui.filters import REVIEW_PATH
from clause_review.ui.mode import mode_switch
from clause_review.ui.overview import overview
from clause_review.ui.source_line import source_line
from contract_viewer import ContractViewer, DecisionBar

ADDRESS_ID = "address"
# assets/pages.js uses these two as well.
OVERVIEW_ID = "overview"
REVIEW_ID = "review"
PASSAGE_PANEL_ID = "passage-panel"
PASSAGE_HEADING_ID = "passage-heading"
PASSAGE_DETAIL_ID = "passage-detail"
VIEWER_ID = "contract-viewer"
DECISION_BAR_ID = "decision-bar"
SHOWN_CONTRACT_ID = "shown-contract"

NO_SELECTION_HEADING = "Source passage"
NO_SELECTION_DETAIL = "Select an answer to see where it comes from."


def page(
    answers: Sequence[Answer], outcomes: Mapping[Question, Outcome], source: Source
) -> Component:
    """Return the overview and the review page. They contain no contract text."""
    return html.Div(
        className="page",
        children=[
            # Changing the address from a callback must not load the page again.
            dcc.Location(id=ADDRESS_ID, refresh="callback-nav"),
            _header(),
            # Both pages are always there, so the review page keeps its selected answer. They are
            # hidden until the browser has read the address.
            html.Main(overview(answers, outcomes), id=OVERVIEW_ID, hidden=True, tabIndex=-1),
            html.Main(_review(answers, outcomes), id=REVIEW_ID, hidden=True, tabIndex=-1),
            _footer(source),
        ],
    )


def _review(answers: Sequence[Answer], outcomes: Mapping[Question, Outcome]) -> list[Component]:
    return [
        html.Section(
            [html.H2("Answers"), *answer_list(answers, outcomes)], className="panel answers"
        ),
        # A click on the panel gives it the focus, so the keys of the decision bar work there.
        html.Section(_passage(), id=PASSAGE_PANEL_ID, className="panel passage", tabIndex=-1),
    ]


def _header() -> Component:
    return html.Header(
        html.Div(
            [
                html.H1("Contract clause review"),
                html.Nav([dcc.Link("Overview", href="/"), dcc.Link("Review", href=REVIEW_PATH)]),
                *mode_switch(),
            ],
            className="bar",
        )
    )


def _footer(source: Source) -> Component:
    return html.Footer(
        [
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
                ]
            ),
            html.P(source_line(source)),
        ]
    )


def _passage() -> list[Component]:
    """Return the panel for the selected answer. The callback fills it part by part.

    The store remembers which contract the viewer has, so its text is not sent again.
    """
    return [
        html.H2(NO_SELECTION_HEADING, id=PASSAGE_HEADING_ID),
        html.P(NO_SELECTION_DETAIL, id=PASSAGE_DETAIL_ID),
        DecisionBar(id=DECISION_BAR_ID, listId=ANSWER_LIST_ID, panelId=PASSAGE_PANEL_ID),
        ContractViewer(id=VIEWER_ID),
        dcc.Store(id=SHOWN_CONTRACT_ID),
    ]
