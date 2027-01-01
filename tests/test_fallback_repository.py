"""Checks when the app reads from Databricks and when from the files."""

import logging
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import pytest
from databricks import sql

from clause_review.data.databricks import Settings
from clause_review.data.databricks_repository import DatabricksRepository
from clause_review.data.fallback_repository import FallbackRepository
from clause_review.data.parquet import write_contracts
from clause_review.data.parquet_repository import ParquetRepository
from clause_review.data.repository import Source
from tests.fake_databricks import ENVIRONMENT, TOKEN, FakeWarehouse

QUOTA = sql.OperationalError(f"{TOKEN}: the daily quota is used up")  # type: ignore[no-untyped-call]
CONTRACT_ID = "invented-002"


class Clock:
    """A clock that a test moves by hand."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def files(data_folder: Path) -> ParquetRepository:
    return ParquetRepository(data_folder)


@pytest.fixture
def repository(
    warehouse: FakeWarehouse,
    files: ParquetRepository,
    clock: Clock,
    caplog: pytest.LogCaptureFixture,
) -> FallbackRepository:
    caplog.set_level(logging.INFO)
    databricks = DatabricksRepository(Settings.from_environment(ENVIRONMENT))
    return FallbackRepository(databricks, files, patience=0.5, clock=clock)


def wait_for(condition: Callable[[], bool]) -> None:
    """Wait for the check in the background."""
    end = time.monotonic() + 10
    while not condition():
        assert time.monotonic() < end, "Nothing happened."
        time.sleep(0.005)


def check(repository: FallbackRepository) -> Source:
    """Let the repository check Databricks, and return what it then reads from."""
    repository.prepare()
    wait_for(lambda: repository.source() is not Source.STARTING)
    return repository.source()


def other_data(folder: Path, copy: Path, file: str, change: str) -> Path:
    """Copy the data, and select the rows of one file with a change."""
    for name in ("contracts", "answers", "labels"):
        source = f"read_parquet('{folder / name}.parquet')"
        query = change.format(rows=source) if name == file else f"FROM {source}"
        with duckdb.connect() as connection:
            connection.execute(f"COPY ({query}) TO '{copy / name}.parquet' (FORMAT parquet)")
    return copy


OTHER_TITLE = "SELECT * REPLACE (title || '!' AS title) FROM {rows}"
OTHER_TEXT = "SELECT * REPLACE (text || '!' AS text) FROM {rows}"
ONE_LESS = "FROM {rows} OFFSET 1"


def test_nothing_is_asked_before_somebody_opens_the_page(
    repository: FallbackRepository, files: ParquetRepository, warehouse: FakeWarehouse
) -> None:
    assert repository.list_answers() == files.list_answers()
    assert repository.list_labels() == files.list_labels()
    assert repository.source() is Source.STARTING
    assert warehouse.connections == []


def test_databricks_is_used_as_soon_as_it_has_answered(
    repository: FallbackRepository,
    files: ParquetRepository,
    warehouse: FakeWarehouse,
    caplog: pytest.LogCaptureFixture,
) -> None:
    assert check(repository) is Source.DATABRICKS
    warehouse.statements.clear()

    assert repository.get_contract(CONTRACT_ID) == files.get_contract(CONTRACT_ID)

    assert len(warehouse.statements) == 1
    assert caplog.messages == ["Contracts are now read from Databricks."]


def test_nobody_waits_while_the_warehouse_starts(
    repository: FallbackRepository, files: ParquetRepository, warehouse: FakeWarehouse
) -> None:
    warehouse.answers.clear()

    with ThreadPoolExecutor(max_workers=8) as pool:
        for _ in range(8):
            pool.submit(repository.prepare)
    contract = repository.get_contract(CONTRACT_ID)

    assert contract == files.get_contract(CONTRACT_ID)
    # Waiting for Databricks would have ended in a switch.
    assert repository.source() is Source.STARTING
    warehouse.answers.set()
    wait_for(lambda: repository.source() is Source.DATABRICKS)
    assert len(warehouse.connections) == 1


@pytest.mark.parametrize(
    ("fault", "reason"),
    [
        (QUOTA, "the daily quota is used up"),
        (ConnectionResetError("reset"), "reset"),
        (None, "did not answer within 0.5 s"),
    ],
    ids=["quota", "network", "timeout"],
)
def test_fault_during_use_switches_to_the_files_and_is_logged_once(
    repository: FallbackRepository,
    files: ParquetRepository,
    warehouse: FakeWarehouse,
    caplog: pytest.LogCaptureFixture,
    fault: Exception | None,
    reason: str,
) -> None:
    check(repository)
    caplog.clear()
    warehouse.error = fault
    if fault is None:
        warehouse.answers.clear()

    first = repository.get_contract(CONTRACT_ID)
    asked = len(warehouse.statements)
    second = repository.get_contract(CONTRACT_ID)
    warehouse.answers.set()

    assert first == second == files.get_contract(CONTRACT_ID)
    assert repository.source() is Source.COPY
    assert len(warehouse.statements) == asked
    (record,) = caplog.records
    assert record.levelname == "WARNING"
    assert record.getMessage().startswith("Contracts are read from the files for at least 60 s.")
    assert reason in record.getMessage()
    assert TOKEN not in caplog.text


def test_visitors_who_wait_at_the_same_time_cause_one_switch(
    repository: FallbackRepository,
    files: ParquetRepository,
    warehouse: FakeWarehouse,
    caplog: pytest.LogCaptureFixture,
) -> None:
    check(repository)
    caplog.clear()
    warehouse.answers.clear()

    with ThreadPoolExecutor(max_workers=4) as pool:
        contracts = list(pool.map(repository.get_contract, [CONTRACT_ID] * 4))
    warehouse.answers.set()

    assert contracts == [files.get_contract(CONTRACT_ID)] * 4
    assert len(caplog.records) == 1


def test_fault_during_the_check_is_logged_without_the_token(
    repository: FallbackRepository, warehouse: FakeWarehouse, caplog: pytest.LogCaptureFixture
) -> None:
    warehouse.error = QUOTA

    assert check(repository) is Source.COPY

    assert caplog.messages == [
        "Contracts are read from the files for at least 60 s. ***: the daily quota is used up"
    ]


def test_opening_a_contract_after_the_pause_brings_databricks_back(
    repository: FallbackRepository, warehouse: FakeWarehouse, clock: Clock
) -> None:
    warehouse.error = QUOTA
    check(repository)
    warehouse.error = None

    clock.now += 59
    repository.get_contract(CONTRACT_ID)
    assert repository.source() is Source.COPY

    clock.now += 1
    repository.get_contract(CONTRACT_ID)
    wait_for(lambda: repository.source() is Source.DATABRICKS)


def test_pause_grows_to_an_hour_until_a_visitor_got_an_answer(
    repository: FallbackRepository,
    warehouse: FakeWarehouse,
    clock: Clock,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def pause_after_a_failed_check() -> int:
        caplog.clear()
        warehouse.error = QUOTA
        clock.now += 3600
        assert check(repository) is Source.COPY
        return int(caplog.messages[0].split("at least ")[1].split(" s.")[0])

    pauses = [pause_after_a_failed_check() for _ in range(8)]
    assert pauses == [60, 120, 240, 480, 960, 1920, 3600, 3600]

    # A check alone does not show that Databricks answers fast enough.
    warehouse.error = None
    clock.now += 3600
    assert check(repository) is Source.DATABRICKS
    warehouse.error = QUOTA
    repository.get_contract(CONTRACT_ID)
    assert pause_after_a_failed_check() == 3600

    warehouse.error = None
    clock.now += 3600
    assert check(repository) is Source.DATABRICKS
    repository.get_contract(CONTRACT_ID)
    warehouse.error = QUOTA
    repository.get_contract(CONTRACT_ID)
    assert pause_after_a_failed_check() == 120


@pytest.mark.parametrize(
    ("file", "change", "reason"),
    [
        ("contracts", OTHER_TITLE, "other answers"),
        ("answers", ONE_LESS, "other answers"),
        ("labels", ONE_LESS, "other labels"),
        ("contracts", OTHER_TEXT, "other contracts"),
    ],
)
def test_databricks_with_other_data_is_not_used(
    repository: FallbackRepository,
    files: ParquetRepository,
    warehouse: FakeWarehouse,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    file: str,
    change: str,
    reason: str,
) -> None:
    warehouse.folder = other_data(warehouse.folder, tmp_path, file, change)

    assert check(repository) is Source.COPY

    assert reason in caplog.text
    assert repository.get_contract(CONTRACT_ID) == files.get_contract(CONTRACT_ID)


def test_text_that_changes_after_the_check_is_never_shown(
    repository: FallbackRepository,
    files: ParquetRepository,
    warehouse: FakeWarehouse,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    check(repository)
    warehouse.folder = other_data(warehouse.folder, tmp_path, "contracts", OTHER_TEXT)

    assert repository.get_contract(CONTRACT_ID) == files.get_contract(CONTRACT_ID)

    assert repository.source() is Source.COPY
    assert f"another text of {CONTRACT_ID}" in caplog.text


def test_contract_that_disappears_after_the_check_comes_from_the_files(
    repository: FallbackRepository,
    files: ParquetRepository,
    warehouse: FakeWarehouse,
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    check(repository)
    write_contracts(tmp_path / "contracts.parquet", [files.get_contract("invented-001")])
    warehouse.folder = tmp_path

    assert repository.get_contract(CONTRACT_ID) == files.get_contract(CONTRACT_ID)

    assert f"no contract {CONTRACT_ID} any more" in caplog.text


def test_unknown_contract_is_an_error_and_no_reason_to_switch(
    repository: FallbackRepository,
) -> None:
    check(repository)

    with pytest.raises(KeyError, match="other"):
        repository.get_contract("other")

    assert repository.source() is Source.DATABRICKS
