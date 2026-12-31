"""Reads the model's answers and the expert labels from Parquet files, for scoring."""

from pathlib import Path

import duckdb

from clause_review.domain.answers import Passage
from clause_review.domain.scoring import Question


class DataFileError(Exception):
    """A data file is missing, unreadable or has content that cannot be right."""


def read_answers(path: Path) -> list[tuple[Question, Passage | None]]:
    """Return the passage the model gave for each question, `None` for "no clause found".

    Raises:
        DataFileError: If the file is missing or a row is not a possible answer.
    """
    return _read_passages(path)


def read_labels(path: Path) -> list[tuple[Question, Passage]]:
    """Return all passages the experts marked, with the question each one belongs to.

    Raises:
        DataFileError: If the file is missing or a row is not a possible label.
    """
    labels = []
    for number, (question, passage) in enumerate(_read_passages(path), start=1):
        if passage is None:
            raise DataFileError(f"{path}, row {number}: a label needs a passage.")
        labels.append((question, passage))
    return labels


def _read_passages(path: Path) -> list[tuple[Question, Passage | None]]:
    if not path.is_file():
        raise DataFileError(f"There is no file {path}.")
    try:
        with duckdb.connect() as connection:
            rows = connection.execute(
                'SELECT contract_id, clause_type, "start", "end", "text" FROM read_parquet(?)',
                [str(path)],
            ).fetchall()
    except duckdb.Error as error:
        raise DataFileError(f"Cannot read {path}: {error}") from error

    passages = []
    for number, row in enumerate(rows, start=1):
        try:
            passages.append(_parse(*row))
        except ValueError as error:
            raise DataFileError(f"{path}, row {number}: {error}") from error
    return passages


def _parse(
    contract_id: str | None,
    clause_type: str | None,
    start: int | None,
    end: int | None,
    text: str | None,
) -> tuple[Question, Passage | None]:
    if not contract_id or not clause_type:
        raise ValueError("The contract or the clause type is missing.")
    question = Question(contract_id, clause_type)
    if start is None and end is None and text is None:
        return question, None
    if start is None or end is None or text is None:
        raise ValueError("Start, end and text must be all there or all missing.")
    return question, Passage(text=text, start=start, end=end)
