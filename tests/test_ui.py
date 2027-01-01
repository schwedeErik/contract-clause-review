"""Sends the same requests as the browser, without starting one."""

import re
from pathlib import Path
from typing import Any

import pytest
from dash import Dash

from clause_review.data.sample import SampleRepository
from clause_review.domain.answers import Answer
from clause_review.ui.app import HEALTH_PATH, create_app
from clause_review.ui.layout import ANSWER_LIST_ID, PASSAGE_ID, answer_row
from clause_review.wsgi import server


@pytest.fixture(scope="module")
def app() -> Dash:
    return create_app(SampleRepository())


@pytest.fixture(scope="module")
def answers() -> dict[str, Answer]:
    return {answer.clause_type: answer for answer in SampleRepository().list_answers()}


def select(app: Dash, answer: Answer | None) -> list[dict[str, Any]]:
    """Select a row in the list and return the parts of the new passage panel."""
    rows = [] if answer is None else [answer_row(answer)]
    body: dict[str, Any] = {
        "output": f"{PASSAGE_ID}.children",
        "outputs": {"id": PASSAGE_ID, "property": "children"},
        "inputs": [{"id": ANSWER_LIST_ID, "property": "selectedRows", "value": rows}],
        "changedPropIds": [f"{ANSWER_LIST_ID}.selectedRows"],
    }
    response = app.server.test_client().post("/_dash-update-component", json=body)
    assert response.status_code == 200
    panel: list[dict[str, Any]] = response.get_json()["response"][PASSAGE_ID]["children"]
    return panel


def test_page_says_that_the_data_is_a_sample(app: Dash) -> None:
    layout = app.server.test_client().get("/_dash-layout").get_data(as_text=True)

    assert "Sample data" in layout
    assert "Governing Law" in layout


def test_selecting_an_answer_passes_its_passage_to_the_viewer(
    app: Dash, answers: dict[str, Answer]
) -> None:
    heading, viewer = select(app, answers["Governing Law"])

    assert heading["props"]["children"] == "Governing Law in Software Support Agreement"
    assert (viewer["namespace"], viewer["type"]) == ("contract_viewer", "ContractViewer")
    props = viewer["props"]
    assert props["quote"] == "governed by the laws of Ireland"
    assert props["text"][props["start"] : props["end"]] == props["quote"]
    assert props["label"] == "Text of Software Support Agreement"


def test_answer_without_a_clause_shows_the_contract_without_a_passage(
    app: Dash, answers: dict[str, Answer]
) -> None:
    _, viewer = select(app, answers["Change Of Control"])

    props = viewer["props"]
    assert props["text"].startswith("SOFTWARE SUPPORT AGREEMENT")
    assert (props["start"], props["end"], props["quote"]) == (None, None, None)


def test_without_a_selection_the_page_asks_for_one(app: Dash) -> None:
    _, hint = select(app, None)

    assert "Select an answer" in hint["props"]["children"]


def test_health_path_answers_without_reading_data(monkeypatch: pytest.MonkeyPatch) -> None:
    repository = SampleRepository()
    client = create_app(repository).server.test_client()

    def fail(*_: object) -> None:
        raise OSError("The data is gone.")

    monkeypatch.setattr(repository, "list_answers", fail)
    monkeypatch.setattr(repository, "get_contract", fail)
    response = client.get(HEALTH_PATH)

    assert response.status_code == 200
    assert response.get_data(as_text=True) == "ok"


def test_production_entry_point_serves_the_page() -> None:
    response = server.test_client().get("/")

    assert response.status_code == 200
    assert "Contract clause review" in response.get_data(as_text=True)


def test_render_checks_the_health_path() -> None:
    blueprint = Path(__file__).parents[1] / "render.yaml"

    assert f"healthCheckPath: {HEALTH_PATH}\n" in blueprint.read_text(encoding="utf-8")


def test_page_loads_the_built_viewer(app: Dash) -> None:
    client = app.server.test_client()
    page = client.get("/").get_data(as_text=True)

    files = re.findall(r'"(/_dash-component-suites/contract_viewer/[^"]+)"', page)

    assert len(files) == 2
    assert [client.get(file).status_code for file in files] == [200, 200]
