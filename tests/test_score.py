"""Runs the scoring command on small Parquet files."""

from collections.abc import Sequence
from pathlib import Path

import duckdb
import pytest

from clause_review.score import main

type Row = tuple[object, ...]

LAW = "governed by the laws of Ireland"

LABELS: list[Row] = [
    ("a", "Governing Law", 10, 41, LAW),
    ("a", "Expiration Date", 50, 61, "ends in May"),
    ("a", "Expiration Date", 90, 102, "ends in June"),
    ("b", "Governing Law", 10, 41, LAW),
    ("b", "Cap On Liability", 60, 78, "limited to the fee"),
]
ANSWERS: list[Row] = [
    ("1", "a", "Governing Law", 0.9, 10, 41, LAW),
    ("2", "a", "Expiration Date", 0.8, 90, 102, "ends in June"),
    ("3", "a", "Cap On Liability", 0.7, 20, 28, "no limit"),
    ("4", "b", "Governing Law", 0.6, None, None, None),
    ("5", "b", "Expiration Date", 0.5, None, None, None),
    ("6", "b", "Cap On Liability", 0.4, 90, 99, "two years"),
]


def write(path: Path, columns: str, rows: Sequence[Row]) -> None:
    with duckdb.connect() as connection:
        connection.execute(f"CREATE TABLE content ({columns})")
        if rows:
            marks = ", ".join("?" for _ in rows[0])
            connection.executemany(f"INSERT INTO content VALUES ({marks})", rows)
        connection.execute(f"COPY content TO '{path}' (FORMAT parquet)")


def write_labels(folder: Path, rows: Sequence[Row]) -> None:
    columns = 'contract_id TEXT, clause_type TEXT, "start" BIGINT, "end" BIGINT, "text" TEXT'
    write(folder / "labels.parquet", columns, rows)


def write_answers(folder: Path, rows: Sequence[Row]) -> None:
    columns = (
        "answer_id TEXT, contract_id TEXT, clause_type TEXT, confidence DOUBLE, "
        '"start" BIGINT, "end" BIGINT, "text" TEXT'
    )
    write(folder / "answers.parquet", columns, rows)


def error_message(folder: Path) -> str:
    """Run the command, expect it to fail and return what it says."""
    with pytest.raises(SystemExit) as stopped:
        main([str(folder)])
    # Text as the exit code is printed as an error, and the command ends with code 1.
    assert isinstance(stopped.value.code, str)
    return stopped.value.code


def test_command_prints_the_error_rate_per_clause_type(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    write_labels(tmp_path, LABELS)
    write_answers(tmp_path, ANSWERS)

    main([str(tmp_path)])

    assert capsys.readouterr().out.splitlines() == [
        "Clause type       Answers  Error rate  Baseline  Wrong passage  Missed clause  False find",
        "Cap On Liability        2      100.0%     50.0%              1              0           1",
        "Expiration Date         2        0.0%     50.0%              0              0           0",
        "Governing Law           2       50.0%    100.0%              0              1           0",
        "All                     6       50.0%     66.7%              1              1           1",
    ]


def test_command_reads_the_data_folder_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    (tmp_path / "data").mkdir()
    write_labels(tmp_path / "data", LABELS)
    write_answers(tmp_path / "data", ANSWERS)
    monkeypatch.chdir(tmp_path)

    main([])

    assert "Governing Law" in capsys.readouterr().out


def test_labels_may_be_empty(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    write_labels(tmp_path, [])
    write_answers(tmp_path, [("1", "a", "Governing Law", 0.9, None, None, None)])

    main([str(tmp_path)])

    assert "0.0%" in capsys.readouterr().out


@pytest.mark.parametrize("missing", ["labels.parquet", "answers.parquet"])
def test_missing_file_is_named(tmp_path: Path, missing: str) -> None:
    write_labels(tmp_path, LABELS)
    write_answers(tmp_path, ANSWERS)
    (tmp_path / missing).unlink()

    assert f"There is no file {tmp_path / missing}" in error_message(tmp_path)


def test_missing_answer_is_named(tmp_path: Path) -> None:
    write_labels(tmp_path, LABELS)
    write_answers(tmp_path, ANSWERS[:-1])

    assert "b / Cap On Liability: 0 answers" in error_message(tmp_path)


def test_second_answer_is_named(tmp_path: Path) -> None:
    write_labels(tmp_path, LABELS)
    write_answers(tmp_path, [*ANSWERS, ("7", *ANSWERS[0][1:])])

    assert "a / Governing Law: 2 answers" in error_message(tmp_path)


def test_file_that_is_not_parquet_is_named(tmp_path: Path) -> None:
    write_answers(tmp_path, ANSWERS)
    (tmp_path / "labels.parquet").write_text("not a Parquet file")

    assert f"Cannot read {tmp_path / 'labels.parquet'}" in error_message(tmp_path)


def test_missing_column_is_named(tmp_path: Path) -> None:
    write_labels(tmp_path, LABELS)
    write(tmp_path / "answers.parquet", "contract_id TEXT, clause_type TEXT", [("a", "Law")])

    message = error_message(tmp_path)

    assert "Cannot read" in message
    assert "start" in message


@pytest.mark.parametrize(
    ("row", "problem"),
    [
        (("1", "a", "Governing Law", 0.9, 10, 41, None), "all there or all missing"),
        (("1", "a", "Governing Law", 0.9, None, None, LAW), "all there or all missing"),
        (("1", "a", "Governing Law", 0.9, 10, 40, LAW), "does not fit"),
        (("1", "a", "Governing Law", 0.9, 10, 10, ""), "needs text"),
        (("1", None, "Governing Law", 0.9, None, None, None), "contract or the clause type"),
        (("1", "a", "", 0.9, None, None, None), "contract or the clause type"),
    ],
)
def test_impossible_answer_is_named_with_its_row(tmp_path: Path, row: Row, problem: str) -> None:
    write_labels(tmp_path, LABELS)
    write_answers(tmp_path, [ANSWERS[1], row])

    message = error_message(tmp_path)

    assert "answers.parquet, row 2" in message
    assert problem in message


def test_label_without_a_passage_is_an_error(tmp_path: Path) -> None:
    write_labels(tmp_path, [("a", "Governing Law", None, None, None)])
    write_answers(tmp_path, ANSWERS)

    assert "labels.parquet, row 1: a label needs a passage" in error_message(tmp_path)
