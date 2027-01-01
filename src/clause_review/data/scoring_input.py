"""Reads the model's answers and the expert labels from Parquet files, for scoring."""

from pathlib import Path

from clause_review.data.rows import DataFileError, parse_passage, read_rows
from clause_review.domain.answers import Passage
from clause_review.domain.scoring import Question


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
    rows = read_rows(
        'SELECT contract_id, clause_type, "start", "end", "text" FROM read_parquet($file1)', path
    )
    passages = []
    for number, (contract_id, clause_type, *passage) in enumerate(rows, start=1):
        try:
            if not contract_id or not clause_type:
                raise ValueError("The contract or the clause type is missing.")
            passages.append((Question(contract_id, clause_type), parse_passage(*passage)))
        except ValueError as error:
            raise DataFileError(f"{path}, row {number}: {error}") from error
    return passages
