"""Sends the same requests as the browser, without starting one."""

from typing import Any

import pytest
from dash import Dash

from clause_review.data.sample import SampleRepository
from clause_review.domain.answers import Answer
from clause_review.ui.app import create_app
from clause_review.ui.layout import ANSWER_LIST_ID, PASSAGE_ID, answer_row


@pytest.fixture(scope="module")
def app() -> Dash:
    return create_app(SampleRepository())


@pytest.fixture(scope="module")
def answers() -> dict[str, Answer]:
    return {answer.clause_type: answer for answer in SampleRepository().list_answers()}


def select(app: Dash, answer: Answer | None) -> str:
    """Select a row in the list and return the new passage panel as JSON text."""
    rows = [] if answer is None else [answer_row(answer)]
    body: dict[str, Any] = {
        "output": f"{PASSAGE_ID}.children",
        "outputs": {"id": PASSAGE_ID, "property": "children"},
        "inputs": [{"id": ANSWER_LIST_ID, "property": "selectedRows", "value": rows}],
        "changedPropIds": [f"{ANSWER_LIST_ID}.selectedRows"],
    }
    response = app.server.test_client().post("/_dash-update-component", json=body)
    assert response.status_code == 200
    panel: str = response.get_data(as_text=True)
    return panel


def test_page_says_that_the_data_is_a_sample(app: Dash) -> None:
    layout = app.server.test_client().get("/_dash-layout").get_data(as_text=True)

    assert "Sample data" in layout
    assert "Governing Law" in layout


def test_selecting_an_answer_marks_its_passage(app: Dash, answers: dict[str, Answer]) -> None:
    panel = select(app, answers["Governing Law"])

    assert '"type":"Mark"' in panel
    assert '"children":"governed by the laws of Ireland"' in panel


def test_answer_without_a_clause_has_a_message(app: Dash, answers: dict[str, Answer]) -> None:
    panel = select(app, answers["Change of Control"])

    assert "No clause found" in panel
    assert "Mark" not in panel


def test_without_a_selection_the_page_asks_for_one(app: Dash) -> None:
    assert "Select an answer" in select(app, None)
