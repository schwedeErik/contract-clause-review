"""Starts the production server with the options of the Docker image."""

import json
import re
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from clause_review.data.repository import Source
from clause_review.domain.scoring import Outcome
from clause_review.ui.answer_list import ANSWER_LIST_ID, answer_row
from clause_review.ui.app import HEALTH_PATH
from clause_review.ui.layout import SHOWN_CONTRACT_ID, VIEWER_ID
from clause_review.ui.source_line import SOURCE_ID, SOURCE_TEXTS, SOURCE_TIMER_ID
from scripts.callback_request import callback_request
from tests.fake_databricks import ENVIRONMENT, TOKEN

DOCKERFILE = Path(__file__).parents[1] / "Dockerfile"


def gunicorn_options() -> list[str]:
    """Return the options in the Dockerfile."""
    command = DOCKERFILE.read_text(encoding="utf-8").partition("\nCMD ")[2].replace("\\\n", "")
    options: list[str] = json.loads(command)[1:]
    return options


@pytest.fixture
def log(tmp_path: Path) -> Path:
    return tmp_path / "log"


@pytest.fixture
def url(data_folder: Path, log: Path) -> Iterator[str]:
    """Start the server with a Databricks that is not there: nothing listens on this port."""
    environment = ENVIRONMENT | {
        "DATABRICKS_HOST": "127.0.0.1",
        "DATA_FOLDER": str(data_folder),
        "PYTHONUNBUFFERED": "1",
    }
    with log.open("wb") as output:
        server = subprocess.Popen(
            [sys.executable, "-m", "gunicorn", "--bind=127.0.0.1:0", *gunicorn_options()],
            env=environment,
            stdout=output,
            stderr=output,
        )
    try:
        yield listening_address(server, log)
    finally:
        server.terminate()
        server.wait(timeout=10)


def listening_address(server: "subprocess.Popen[bytes]", log: Path) -> str:
    end = time.monotonic() + 30
    while time.monotonic() < end and server.poll() is None:
        if match := re.search(r"Listening at: (http://[\d.:]+)", log.read_text()):
            return match[1]
        time.sleep(0.05)
    raise RuntimeError(f"The server did not start: {log.read_text()}")


def fetch(url: str, body: dict[str, Any] | None = None) -> str:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(url, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10) as response:
        content: bytes = response.read()
    return content.decode()


def test_forked_worker_answers_while_databricks_cannot_be_reached(
    url: str, log: Path, answers: dict[str, Any]
) -> None:
    callbacks = json.loads(fetch(f"{url}/_dash-dependencies"))

    def send(output: str, values: dict[str, Any]) -> dict[str, Any]:
        body = callback_request(callbacks, output, values)
        response: dict[str, Any] = json.loads(fetch(f"{url}/_dash-update-component", body))
        changes: dict[str, Any] = response["response"]
        return changes

    # The first contract starts the check, and the second one is read while it runs.
    texts = [
        send(
            f"{VIEWER_ID}.text",
            {
                f"{ANSWER_LIST_ID}.selectedRows": [
                    answer_row(answers[f"invented-00{number}-3"], Outcome.RIGHT_PASSAGE)
                ],
                f"{SHOWN_CONTRACT_ID}.data": None,
            },
        )[VIEWER_ID]["text"]
        for number in (2, 3)
    ]
    line = send(
        f"{SOURCE_ID}.children",
        {f"{SOURCE_TIMER_ID}.n_intervals": 1, f"{SHOWN_CONTRACT_ID}.data": None},
    )

    assert [text[:19] for text in texts] == ["INVENTED CONTRACT 2", "INVENTED CONTRACT 3"]
    assert line[SOURCE_ID]["children"] == SOURCE_TEXTS[Source.STARTING]
    assert fetch(f"{url}{HEALTH_PATH}") == "ok"
    assert TOKEN not in log.read_text()
