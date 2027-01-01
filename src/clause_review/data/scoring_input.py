"""Reads the model's answers and the expert labels from Parquet files, for scoring."""

from collections.abc import Callable
from pathlib import Path
from typing import Any

from clause_review.data.rows import (
    LIST_PASSAGES,
    DataFileError,
    parse_labels,
    parse_passages,
    read_rows,
)
from clause_review.domain.answers import Passage
from clause_review.domain.scoring import Question


def read_answers(path: Path) -> list[tuple[Question, Passage | None]]:
    """Return the passage the model gave for each question, `None` for "no clause found".

    Raises:
        DataFileError: If the file is missing or a row is not a possible answer.
    """
    return _parse(path, parse_passages)


def read_labels(path: Path) -> list[tuple[Question, Passage]]:
    """Return all passages the experts marked, with the question each one belongs to.

    Raises:
        DataFileError: If the file is missing or a row is not a possible label.
    """
    return _parse(path, parse_labels)


def _parse[T](path: Path, parse: Callable[[list[tuple[Any, ...]]], T]) -> T:
    rows = read_rows(LIST_PASSAGES.format(table="read_parquet($file1)"), path)
    try:
        return parse(rows)
    except ValueError as error:
        raise DataFileError(f"{path}, {error}") from error
