"""Checks what the page says about its source, with an imitation of Databricks."""

import json
import logging
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from threading import Thread
from typing import Any

import pytest
from dash import Dash
from databricks import sql
from playwright.sync_api import expect, sync_playwright
from werkzeug.serving import make_server

from clause_review.data.repository import Source
from clause_review.data.sources import open_repository
from clause_review.domain.answers import Answer
from clause_review.domain.scoring import Outcome
from clause_review.ui import source_line
from clause_review.ui.answer_list import ANSWER_LIST_ID, answer_row
from clause_review.ui.app import HEALTH_PATH, create_app
from clause_review.ui.filters import REVIEW_PATH
from clause_review.ui.layout import SHOWN_CONTRACT_ID, VIEWER_ID
from clause_review.ui.source_line import SOURCE_ID, SOURCE_TEXTS, SOURCE_TIMER_ID
from scripts.callback_request import callback_request
from tests.fake_databricks import ENVIRONMENT, TOKEN, FakeWarehouse

QUOTA = sql.OperationalError(f"{TOKEN}: the daily quota is used up")  # type: ignore[no-untyped-call]


@pytest.fixture
def app(warehouse: FakeWarehouse, data_folder: Path) -> Dash:
    return create_app(open_repository(data_folder, ENVIRONMENT))


@pytest.fixture
def url(app: Dash) -> Iterator[str]:
    server = make_server("127.0.0.1", 0, app.server, threaded=True)
    thread = Thread(target=server.serve_forever)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    thread.join()
    server.server_close()


@pytest.mark.parametrize(
    "environment",
    [{}, {"DATABRICKS_TOKEN": TOKEN}, ENVIRONMENT | {"DATABRICKS_HOST": "not a host"}],
    ids=["no settings", "only the token", "wrong host"],
)
def test_without_usable_settings_the_page_says_that_it_reads_the_files(
    data_folder: Path, environment: dict[str, str], caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.INFO)

    client = create_app(open_repository(data_folder, environment)).server.test_client()

    assert SOURCE_TEXTS[Source.FILES] in client.get("/_dash-layout").get_data(as_text=True)
    # Nothing can change, so the browser does not ask again.
    assert SOURCE_ID not in client.get("/_dash-dependencies").get_data(as_text=True)
    assert "Databricks is not used. " in caplog.text
    assert "DATABRICKS_HOST" in caplog.text
    assert TOKEN not in caplog.text


def test_app_starts_and_is_healthy_without_asking_databricks(
    app: Dash, warehouse: FakeWarehouse
) -> None:
    client = app.server.test_client()

    assert client.get(HEALTH_PATH).get_data(as_text=True) == "ok"
    assert SOURCE_TEXTS[Source.STARTING] in client.get("/_dash-layout").get_data(as_text=True)
    assert warehouse.connections == []


def test_start_loads_neither_pandas_nor_the_client_of_the_connector(data_folder: Path) -> None:
    """They need about as much memory as the rest of the app, which many starts never use."""
    code = (
        "import sys, clause_review.wsgi;"
        "sys.exit(any(name in sys.modules for name in ('pandas', 'databricks.sql.client')))"
    )
    environment = ENVIRONMENT | {"DATA_FOLDER": str(data_folder)}

    assert (
        subprocess.run([sys.executable, "-c", code], env=environment, check=False).returncode == 0
    )


def test_line_follows_the_source_while_the_page_is_open(
    url: str,
    warehouse: FakeWarehouse,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(source_line, "_STARTING_SECONDS", 0.2)
    warehouse.answers.clear()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.goto(f"{url}{REVIEW_PATH}")
        line = page.locator(f"#{SOURCE_ID}")
        expect(line).to_have_text(SOURCE_TEXTS[Source.STARTING])

        warehouse.answers.set()
        expect(line).to_have_text(SOURCE_TEXTS[Source.DATABRICKS])

        warehouse.error = QUOTA
        page.get_by_role("gridcell", name="Governing Law").first.click()
        expect(page.get_by_role("region", name="Text of Invented contract")).to_be_visible()
        expect(line).to_have_text(SOURCE_TEXTS[Source.COPY])
        browser.close()


def test_token_is_in_no_response_and_no_log(
    app: Dash,
    warehouse: FakeWarehouse,
    answers: dict[str, Answer],
    caplog: pytest.LogCaptureFixture,
) -> None:
    caplog.set_level(logging.DEBUG)
    warehouse.error = QUOTA
    client = app.server.test_client()
    layout = client.get("/_dash-layout").get_data(as_text=True)
    callbacks = client.get("/_dash-dependencies").get_json()

    def send(output: str, values: dict[str, Any]) -> str:
        body = callback_request(callbacks, output, values)
        response = client.post("/_dash-update-component", json=body)
        assert response.status_code == 200
        text: str = response.get_data(as_text=True)
        return text

    row = answer_row(answers["invented-002-3"], Outcome.RIGHT_PASSAGE)
    contract = send(
        f"{VIEWER_ID}.text",
        {f"{ANSWER_LIST_ID}.selectedRows": [row], f"{SHOWN_CONTRACT_ID}.data": None},
    )
    line = ""
    end = time.monotonic() + 10
    while SOURCE_TEXTS[Source.COPY] not in line:
        assert time.monotonic() < end
        line = send(
            f"{SOURCE_ID}.children",
            {f"{SOURCE_TIMER_ID}.n_intervals": 1, f"{SHOWN_CONTRACT_ID}.data": "invented-002"},
        )

    assert "INVENTED CONTRACT 2" in json.loads(contract)["response"][VIEWER_ID]["text"]
    assert "the daily quota is used up" in caplog.text
    page = client.get("/").get_data(as_text=True)
    for text in (page, layout, json.dumps(callbacks), contract, line, caplog.text):
        assert TOKEN not in text
