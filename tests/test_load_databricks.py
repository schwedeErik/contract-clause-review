"""Runs the loading command against a small imitation of Databricks, without a network."""

import re
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import IO

import duckdb
import pytest
from databricks import sql

from clause_review import load_databricks
from clause_review.data.databricks_tables import (
    ANSWERS,
    TABLES,
    LoadError,
    Row,
    Table,
    create_statement,
    fill_statement,
    load,
    read_files,
)

type WriteAnswers = Callable[[Sequence[Row]], None]

TOKEN = "invented-token"
# One load creates the schema and the volume, then creates and uploads three tables. The
# transaction begins, fills and reads three tables, and commits.
BEGIN = 2 + 3 * 2 + 1
STATEMENTS = BEGIN + 3 * 2 + 1


class FakeDatabricks:
    """Keeps uploaded files and tables, and shows changed rows to others only after COMMIT.

    It understands only the statements of `load`. `fail_at` is the number of the statement that
    fails, `damage` changes a row while a table is filled.
    """

    def __init__(self, folder: Path) -> None:
        self.folder = folder
        self.statements: list[str] = []
        self.published: dict[str, list[Row]] = {}
        self.changed: dict[str, list[Row]] = {}
        self.result: list[Row] = []
        self.fail_at: int | None = None
        self.damage = False

    def cursor(self) -> "FakeDatabricks":
        return self

    def close(self) -> None:
        pass

    def fetchall(self) -> Sequence[Row]:
        return self.result

    def execute(self, operation: str, *, input_stream: IO[bytes] | None = None) -> None:
        self.statements.append(operation)
        if len(self.statements) == self.fail_at:
            raise sql.OperationalError("the daily quota is used up")  # type: ignore[no-untyped-call]
        if operation.startswith("CREATE TABLE"):
            self.published.setdefault(self._table(operation), [])
        elif operation.startswith("PUT"):
            assert input_stream is not None
            self._file(operation).write_bytes(input_stream.read())
        elif operation.startswith("INSERT OVERWRITE"):
            assert "BEGIN TRANSACTION" in self.statements
            rows = duckdb.read_parquet(str(self._file(operation))).fetchall()
            self.changed[self._table(operation)] = rows[:-1] if self.damage else rows
        elif operation.startswith("SELECT"):
            self.result = (self.published | self.changed)[self._table(operation)]
        elif operation == "COMMIT":
            self.published |= self.changed
            self.changed = {}
        elif operation == "ROLLBACK":
            self.changed = {}

    def _table(self, operation: str) -> str:
        match = re.search(r"`main`\.`review`\.`(\w+)`", operation)
        assert match
        return match[1]

    def _file(self, operation: str) -> Path:
        match = re.search(r"'/Volumes/main/review/upload/(\w+\.parquet)'", operation)
        assert match
        return self.folder / match[1]


@pytest.fixture
def databricks(tmp_path_factory: pytest.TempPathFactory) -> FakeDatabricks:
    return FakeDatabricks(tmp_path_factory.mktemp("volume"))


@pytest.fixture(autouse=True)
def environment(monkeypatch: pytest.MonkeyPatch, databricks: FakeDatabricks) -> None:
    for name, value in {
        "HOST": "dbc-example.cloud.databricks.com",
        "HTTP_PATH": "/sql/1.0/warehouses/0123456789abcdef",
        "TOKEN": TOKEN,
        "CATALOG": "main",
        "SCHEMA": "review",
    }.items():
        monkeypatch.setenv(f"DATABRICKS_{name}", value)

    @contextmanager
    def connect(**_: object) -> Iterator[FakeDatabricks]:
        yield databricks

    monkeypatch.setattr(sql, "connect", connect)


def error_message(folder: Path) -> str:
    """Run the command, expect it to fail and return what it says."""
    with pytest.raises(SystemExit) as stopped:
        load_databricks.main([str(folder)])
    assert isinstance(stopped.value.code, str)
    return stopped.value.code


def test_command_fills_the_tables_and_prints_the_row_counts(
    upload_folder: Path, databricks: FakeDatabricks, capsys: pytest.CaptureFixture[str]
) -> None:
    load_databricks.main([str(upload_folder)])

    assert databricks.published == read_files(upload_folder)
    assert len(databricks.statements) == STATEMENTS
    output = capsys.readouterr().out
    assert output.splitlines()[1:] == [
        "contracts     2 rows, all equal to the file",
        "answers       2 rows, all equal to the file",
        "labels        1 rows, all equal to the file",
    ]
    assert TOKEN not in output


def test_second_run_replaces_the_rows(
    upload_folder: Path, databricks: FakeDatabricks, write_answer_rows: WriteAnswers
) -> None:
    load_databricks.main([str(upload_folder)])
    write_answer_rows([("3", "b", "Governing Law", 0.5, None, None, None)])
    load_databricks.main([str(upload_folder)])

    assert databricks.published == read_files(upload_folder)


@pytest.mark.parametrize("fail_at", range(1, STATEMENTS + 1))
def test_failed_run_keeps_the_earlier_rows(
    upload_folder: Path, databricks: FakeDatabricks, write_answer_rows: WriteAnswers, fail_at: int
) -> None:
    load_databricks.main([str(upload_folder)])
    before = dict(databricks.published)
    write_answer_rows([("3", "b", "Governing Law", 0.5, None, None, None)])
    databricks.statements.clear()
    databricks.fail_at = fail_at

    message = error_message(upload_folder)

    assert "no table was left partly filled. the daily quota is used up" in message
    assert databricks.published == before
    assert databricks.changed == {}
    assert ("ROLLBACK" in databricks.statements) == (fail_at > BEGIN)


def test_first_run_that_fails_leaves_empty_tables(
    upload_folder: Path, databricks: FakeDatabricks
) -> None:
    databricks.fail_at = STATEMENTS

    error_message(upload_folder)

    assert databricks.published == {table.name: [] for table in TABLES}


def test_lost_row_is_noticed_before_the_commit(
    upload_folder: Path, databricks: FakeDatabricks
) -> None:
    databricks.damage = True

    assert "contracts: 1 rows in Databricks, 2 in the file" in error_message(upload_folder)
    assert "COMMIT" not in databricks.statements


def test_changed_character_is_noticed_before_the_commit(
    upload_folder: Path, databricks: FakeDatabricks
) -> None:
    rows = read_files(upload_folder)
    contract_id, title, text = rows["contracts"][0]
    rows["contracts"][0] = (contract_id, title, str(text).replace("é", "e"))

    with pytest.raises(LoadError, match="contracts: 1 of 2 rows changed on the way"):
        load(databricks, "main", "review", upload_folder, rows)

    assert databricks.published["contracts"] == []


@pytest.mark.parametrize("table", TABLES, ids=lambda table: table.name)
def test_missing_file_is_named_before_anything_is_sent(
    upload_folder: Path, databricks: FakeDatabricks, table: Table
) -> None:
    file = upload_folder / table.file_name
    file.unlink()

    assert (
        error_message(upload_folder) == f"Nothing was sent to Databricks. There is no file {file}."
    )
    assert databricks.statements == []


def test_missing_setting_is_named_before_anything_is_sent(
    upload_folder: Path, databricks: FakeDatabricks, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("DATABRICKS_TOKEN")

    assert "Missing settings: DATABRICKS_TOKEN." in error_message(upload_folder)
    assert databricks.statements == []


@pytest.mark.parametrize(
    ("answers", "problem"),
    [
        ([], "has no rows"),
        ([("1", "b", "Governing Law", 0.5, None, None, None)] * 2, "1 is there twice"),
        ([("1", "c", "Governing Law", 0.5, None, None, None)], "row 1: no contract c"),
        ([("1", "a", "Governing Law", 0.5, 0, 6, "a text")], "row 1: the passage is not at its"),
    ],
)
def test_answers_that_cannot_be_right_are_not_sent(
    upload_folder: Path,
    databricks: FakeDatabricks,
    write_answer_rows: WriteAnswers,
    answers: list[Row],
    problem: str,
) -> None:
    write_answer_rows(answers)

    message = error_message(upload_folder)

    assert "answers.parquet" in message
    assert problem in message
    assert databricks.statements == []


def test_statements_for_one_table() -> None:
    assert create_statement(ANSWERS, "main", "review").splitlines()[:5] == [
        "CREATE TABLE IF NOT EXISTS `main`.`review`.`answers` (",
        "  `answer_id` STRING NOT NULL COMMENT 'Id of the answer. Unique',",
        "  `contract_id` STRING NOT NULL COMMENT 'Points to contracts.contract_id',",
        "  `clause_type` STRING NOT NULL COMMENT 'Kind of clause the model looked for',",
        "  `confidence` DOUBLE NOT NULL COMMENT 'How sure the model is, from 0 to 1',",
    ]
    assert fill_statement(ANSWERS, "main", "review") == (
        "INSERT OVERWRITE `main`.`review`.`answers` (`answer_id`, `contract_id`, `clause_type`, "
        "`confidence`, `start`, `end`, `text`)\n"
        "SELECT CAST(`answer_id` AS STRING), CAST(`contract_id` AS STRING), "
        "CAST(`clause_type` AS STRING), CAST(`confidence` AS DOUBLE), CAST(`start` AS BIGINT), "
        "CAST(`end` AS BIGINT), CAST(`text` AS STRING)\n"
        "FROM read_files('/Volumes/main/review/upload/answers.parquet', format => 'parquet', "
        "allow_nontransactional_read => 'true')"
    )


def test_explanations_are_valid_sql_text() -> None:
    for table in TABLES:
        comments = [table.comment, *(column.comment for column in table.columns)]
        assert not any("'" in comment or "\\" in comment for comment in comments)
