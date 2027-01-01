"""Sends the same requests as the browser, without starting one."""

import re
import runpy
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
from dash import Dash

from clause_review.data.parquet_repository import ParquetRepository
from clause_review.data.repository import RepositoryError
from clause_review.domain.answers import Answer, Contract
from clause_review.domain.labels import CLAUSE_TYPES
from clause_review.domain.scoring import Outcome, Question, judge_all, tally
from clause_review.ui.answer_list import (
    ANSWER_COUNT_ID,
    ANSWER_LIST_ID,
    CLAUSE_TYPE_FILTER_ID,
    CONTRACT_FILTER_ID,
    RESULT_FILTER_ID,
    UP_TO_ID,
    answer_row,
)
from clause_review.ui.app import HEALTH_PATH, create_app
from clause_review.ui.layout import (
    DECISION_BAR_ID,
    PASSAGE_DETAIL_ID,
    PASSAGE_HEADING_ID,
    SHOWN_CONTRACT_ID,
    VIEWER_ID,
)
from clause_review.ui.wording import confidence_text
from contract_viewer import ReviewPlanner
from scripts.callback_request import callback_request

type Update = dict[str, dict[str, Any]]


class RecordingRepository(ParquetRepository):
    """Remembers which contracts were read, and fails if it is told to."""

    def __init__(self, folder: Path) -> None:
        super().__init__(folder)
        self.read: list[str] = []
        self.broken = False

    def get_contract(self, contract_id: str) -> Contract:
        if self.broken:
            raise RepositoryError("The data is gone.")
        self.read.append(contract_id)
        return super().get_contract(contract_id)


@pytest.fixture
def recording(data_folder: Path) -> RecordingRepository:
    return RecordingRepository(data_folder)


@pytest.fixture
def app(recording: RecordingRepository) -> Dash:
    return create_app(recording)


def send(app: Dash, output: str, values: dict[str, Any]) -> Update:
    """Run the callback with this output and return the properties it changes, by component."""
    client = app.server.test_client()
    callbacks = client.get("/_dash-dependencies").get_json()
    response = client.post(
        "/_dash-update-component", json=callback_request(callbacks, output, values)
    )
    assert response.status_code == 200
    update: Update = response.get_json()["response"]
    return update


def select(app: Dash, answer: Answer | None, shown_contract: str | None = None) -> Update:
    """Select a row of the list while the viewer shows a contract."""
    return send(
        app,
        f"{VIEWER_ID}.text",
        {
            f"{ANSWER_LIST_ID}.selectedRows": [] if answer is None else [answer_row(answer)],
            f"{SHOWN_CONTRACT_ID}.data": shown_contract,
        },
    )


def test_page_names_its_sources_and_contains_no_contract_text(
    app: Dash, recording: RecordingRepository
) -> None:
    layout = app.server.test_client().get("/_dash-layout").get_data(as_text=True)

    assert "They can be wrong, and nobody has corrected them." in layout
    assert "It is not the chance that the answer is right." in layout
    assert "CUAD" in layout
    assert "CC BY 4.0" in layout
    assert "INVENTED CONTRACT" not in layout
    assert recording.read == []


def test_overview_says_how_many_answers_are_right(
    app: Dash, recording: RecordingRepository, answers: dict[str, Answer]
) -> None:
    marked = {question for question, _ in recording.list_labels()}
    right = sum(
        (answer.passage is not None) == ((answer.contract_id, answer.clause_type) in marked)
        for answer in answers.values()
    )
    layout = app.server.test_client().get("/_dash-layout").get_data(as_text=True)

    assert 0 < right < 816
    assert f"The model is right in {right} of 816 answers" in layout


def test_overview_counts_each_kind_of_error(app: Dash, recording: RecordingRepository) -> None:
    outcomes = judge_all(
        (
            (Question(answer.contract_id, answer.clause_type), answer.passage)
            for answer in recording.list_answers()
        ),
        recording.list_labels(),
    )
    counts = tally(outcomes.values()).counts
    layout = app.server.test_client().get("/_dash-layout").get_data(as_text=True)

    shown = re.findall(r'"children":(\d+)\},"type":"Strong"[^}]*\}," ([^"]+)"', layout)

    assert {text: int(number) for number, text in shown} == {
        "right": counts[Outcome.RIGHT_PASSAGE] + counts[Outcome.RIGHT_NO_CLAUSE],
        "found a clause that is not there": counts[Outcome.FALSE_FIND],
        "marked the wrong passage": counts[Outcome.WRONG_PASSAGE],
        "missed a clause": counts[Outcome.MISSED_CLAUSE],
    }


def test_planner_gets_each_answer_once_with_its_result(
    app: Dash, recording: RecordingRepository, answers: dict[str, Answer]
) -> None:
    outcomes = judge_all(
        ((Question(a.contract_id, a.clause_type), a.passage) for a in answers.values()),
        recording.list_labels(),
    )
    (planner,) = (part for part in app.layout._traverse() if isinstance(part, ReviewPlanner))
    clauses = vars(planner)["clauses"]

    assert [clause["name"] for clause in clauses] == sorted(CLAUSE_TYPES)
    for clause in clauses:
        for kind in ("right", "wrong"):
            assert sorted(clause[kind]) == sorted(
                answer.confidence
                for answer in answers.values()
                if answer.clause_type == clause["name"]
                if outcomes[Question(answer.contract_id, answer.clause_type)].is_right
                == (kind == "right")
            )


def test_mode_is_set_once_and_before_anything_is_drawn(app: Dash) -> None:
    client = app.server.test_client()
    page = client.get("/").get_data(as_text=True)
    head, _, body = page.partition("</head>")

    assert head.count("mode.js") == 1
    assert "mode.js" not in body
    files = re.findall(r'(?:href|src)="(/assets/[^"?]+)', page)
    assert len(files) == len(set(files)) == 6
    for file in files:
        with client.get(file) as response:
            assert response.status_code == 200


def test_selecting_an_answer_shows_its_passage_in_the_contract(
    app: Dash, answers: dict[str, Answer]
) -> None:
    update = select(app, answers["invented-002-3"])

    viewer = update[VIEWER_ID]
    assert update[PASSAGE_HEADING_ID]["children"] == "Governing Law"
    assert update[PASSAGE_DETAIL_ID]["children"].startswith("Invented contract 002, confidence ")
    assert viewer["quote"] == "Governing Law: what contract 2 says about it."
    assert viewer["text"][viewer["start"] : viewer["end"]] == viewer["quote"]
    assert viewer["label"] == "Text of Invented contract 002"
    assert update[SHOWN_CONTRACT_ID]["data"] == "invented-002"
    assert update[DECISION_BAR_ID]["answerId"] == "invented-002-3"


def test_text_is_not_read_or_sent_again_for_the_same_contract(
    app: Dash, recording: RecordingRepository, answers: dict[str, Answer]
) -> None:
    update = select(app, answers["invented-001-1"], shown_contract="invented-001")

    assert "text" not in update[VIEWER_ID]
    assert update[VIEWER_ID]["quote"] == "Renewal Term: what contract 1 says about it."
    assert recording.read == []


def test_answer_without_a_clause_shows_the_contract_without_a_passage(
    app: Dash, answers: dict[str, Answer]
) -> None:
    viewer = select(app, answers["invented-002-2"], shown_contract="invented-001")[VIEWER_ID]

    assert viewer["text"].startswith("INVENTED CONTRACT 2")
    assert (viewer["start"], viewer["end"], viewer["quote"]) == (None, None, None)


def test_without_a_selection_the_page_asks_for_one(app: Dash) -> None:
    update = select(app, None, shown_contract="invented-001")

    assert "Select an answer" in update[PASSAGE_DETAIL_ID]["children"]
    assert update[VIEWER_ID]["text"] is None
    assert update[SHOWN_CONTRACT_ID]["data"] is None
    assert update[DECISION_BAR_ID]["answerId"] is None


def test_page_from_an_older_version_is_told_to_load_again(
    app: Dash, answers: dict[str, Answer]
) -> None:
    gone = replace(answers["invented-002-3"], answer_id="no-longer-there")

    update = select(app, gone, shown_contract="invented-002")

    assert "Load the page again" in update[PASSAGE_DETAIL_ID]["children"]
    assert update[VIEWER_ID]["text"] is None
    assert update[DECISION_BAR_ID]["answerId"] is None


def test_contract_that_cannot_be_read_replaces_the_last_one_with_a_message(
    app: Dash,
    recording: RecordingRepository,
    answers: dict[str, Answer],
    caplog: pytest.LogCaptureFixture,
) -> None:
    recording.broken = True

    update = select(app, answers["invented-002-3"], shown_contract="invented-001")

    assert "cannot be loaded" in update[PASSAGE_DETAIL_ID]["children"]
    assert update[VIEWER_ID]["text"] is None
    assert update[SHOWN_CONTRACT_ID]["data"] is None
    assert update[DECISION_BAR_ID]["answerId"] is None
    assert "The data is gone." in caplog.text


@pytest.mark.parametrize(
    ("clause_type", "contract_id", "result", "columns", "count"),
    [
        (None, None, None, set(), "816 answers"),
        ("Governing Law", None, None, {"clause_type"}, "102 of 816 answers"),
        (None, "invented-007", None, {"contract_id"}, "8 of 816 answers"),
        (None, "invented-007", "not-found", {"contract_id", "answer"}, "2 of 816 answers"),
        (None, None, "uncertain", {"confidence"}, "408 of 816 answers"),
        ("Governing Law", "invented-007", None, {"clause_type", "contract_id"}, "1 of 816 answers"),
    ],
)
def test_filters_narrow_the_list_and_say_how_many_answers_are_left(
    app: Dash,
    clause_type: str | None,
    contract_id: str | None,
    result: str | None,
    columns: set[str],
    count: str,
) -> None:
    update = send(
        app,
        f"{ANSWER_LIST_ID}.filterModel",
        {
            f"{CLAUSE_TYPE_FILTER_ID}.value": clause_type,
            f"{CONTRACT_FILTER_ID}.value": contract_id,
            f"{RESULT_FILTER_ID}.value": result,
            f"{UP_TO_ID}.data": None,
        },
    )

    assert set(update[ANSWER_LIST_ID]["filterModel"]) == columns
    assert update[ANSWER_COUNT_ID]["children"] == count


def test_list_says_that_it_shows_only_the_least_confident_answers(
    app: Dash, answers: dict[str, Answer]
) -> None:
    update = send(
        app,
        f"{ANSWER_LIST_ID}.filterModel",
        {
            f"{CLAUSE_TYPE_FILTER_ID}.value": "Governing Law",
            f"{CONTRACT_FILTER_ID}.value": None,
            f"{RESULT_FILTER_ID}.value": None,
            f"{UP_TO_ID}.data": 0.25,
        },
    )
    shown = [
        a for a in answers.values() if a.clause_type == "Governing Law" if a.confidence <= 0.25
    ]

    assert set(update[ANSWER_LIST_ID]["filterModel"]) == {"clause_type", "confidence"}
    assert update[ANSWER_COUNT_ID]["children"] == (
        f"{len(shown)} of 816 answers, the least confident ones"
    )


def test_an_answer_opens_by_itself_if_the_filters_leave_only_this_one(
    app: Dash, answers: dict[str, Answer]
) -> None:
    only = next(iter(answers.values()))
    filters = {
        f"{CLAUSE_TYPE_FILTER_ID}.value": only.clause_type,
        f"{CONTRACT_FILTER_ID}.value": only.contract_id,
        f"{RESULT_FILTER_ID}.value": None,
        f"{UP_TO_ID}.data": None,
    }

    update = send(app, f"{ANSWER_LIST_ID}.filterModel", filters)
    assert update[ANSWER_LIST_ID]["selectedRows"] == [answer_row(only)]

    # With several answers, the visitor chooses, and an open one stays open.
    filters[f"{CONTRACT_FILTER_ID}.value"] = None
    update = send(app, f"{ANSWER_LIST_ID}.filterModel", filters)
    assert "selectedRows" not in update[ANSWER_LIST_ID]


def test_list_gets_only_the_start_of_a_long_passage(answers: dict[str, Answer]) -> None:
    answer = answers["invented-002-3"]
    assert answer.passage is not None
    long_text = "The  parties\nagree " * 100

    row = answer_row(
        Answer(
            answer_id="long",
            contract_id="c",
            contract_title="Title",
            clause_type="Governing Law",
            confidence=0.5,
            passage=type(answer.passage)(long_text, 0, len(long_text)),
        )
    )

    assert row["answer"].startswith("The parties agree The parties")
    assert len(row["answer"]) == 121


@pytest.mark.parametrize(
    ("confidence", "text"), [(0.137, "14%"), (0.994, "99%"), (0.996, ">99%"), (1.0, ">99%")]
)
def test_confidence_never_reads_as_certain(confidence: float, text: str) -> None:
    assert confidence_text(confidence) == text


def test_health_path_answers_without_reading_data(
    app: Dash, recording: RecordingRepository
) -> None:
    recording.broken = True

    response = app.server.test_client().get(HEALTH_PATH)

    assert response.status_code == 200
    assert response.get_data(as_text=True) == "ok"


def test_production_entry_point_serves_the_data_folder(
    monkeypatch: pytest.MonkeyPatch, data_folder: Path
) -> None:
    monkeypatch.setenv("DATA_FOLDER", str(data_folder))

    client = runpy.run_module("clause_review.wsgi")["server"].test_client()

    assert "Contract clause review" in client.get("/").get_data(as_text=True)
    assert "Invented contract 102" in client.get("/_dash-layout").get_data(as_text=True)


def test_start_without_data_names_the_missing_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("DATA_FOLDER", str(tmp_path))

    with pytest.raises(SystemExit, match=r"Cannot start the app\. There is no file .*answers"):
        runpy.run_module("clause_review", run_name="__main__")


def test_render_checks_the_health_path() -> None:
    blueprint = Path(__file__).parents[1] / "render.yaml"

    assert f"healthCheckPath: {HEALTH_PATH}\n" in blueprint.read_text(encoding="utf-8")


def test_page_loads_the_built_viewer(app: Dash) -> None:
    client = app.server.test_client()
    page = client.get("/").get_data(as_text=True)

    files = re.findall(r'"(/_dash-component-suites/contract_viewer/[^"]+)"', page)

    assert len(files) == 2
    assert [client.get(file).status_code for file in files] == [200, 200]
