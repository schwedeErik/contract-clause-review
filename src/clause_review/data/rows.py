"""Reads rows from Parquet files, and turns the rows of any source into answers."""

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import duckdb

from clause_review.data.repository import RepositoryError
from clause_review.domain.answers import Answer, Passage
from clause_review.domain.scoring import Question

# For `str.format` with the two tables. Every source understands this SQL and the one below.
# A left join, so an answer about a contract that is not there is noticed and not left out.
# Parquet stores each column on its own, so this does not read the contract texts.
LIST_ANSWERS = """
    SELECT
        answer_id, answers.contract_id, contracts.title, clause_type, confidence,
        answers.start, answers.end, answers.text
    FROM {answers} AS answers
    LEFT JOIN {contracts} AS contracts USING (contract_id)
    ORDER BY answer_id
"""
# The passages of answers or labels, each with its question.
LIST_PASSAGES = """
    SELECT contract_id, clause_type, passages.start, passages.end, passages.text
    FROM {table} AS passages
"""


class DataFileError(RepositoryError):
    """A data file is missing, unreadable or has content that cannot be right."""


def read_rows(query: str, *paths: Path, **values: str) -> list[tuple[Any, ...]]:
    """Run a query over Parquet files and return its rows.

    The query names the files `$file1`, `$file2` and so on, in the order of `paths`, and the
    values by their keywords. Each call opens a database of its own in memory, so it is safe to call
    from several threads and after the fork of a server process.

    Raises:
        DataFileError: If a file is missing or the query does not fit its content.
    """
    for path in paths:
        if not path.is_file():
            raise DataFileError(f"There is no file {path}.")
    files = {f"file{number}": str(path) for number, path in enumerate(paths, start=1)}
    try:
        # More threads would only cost memory: the files are small and the host has one processor.
        with duckdb.connect(config={"threads": 1}) as connection:
            return connection.execute(query, files | values).fetchall()
    except duckdb.Error as error:
        names = " and ".join(str(path) for path in paths)
        raise DataFileError(f"Cannot read {names}: {error}") from error


def parse_answers(rows: Iterable[tuple[Any, ...]]) -> list[Answer]:
    """Return the answers in the rows of `LIST_ANSWERS`.

    Raises:
        ValueError: If a row is not a possible answer or an id occurs twice. It names the answer.
    """
    answers: dict[str, Answer] = {}
    for row in rows:
        try:
            answer = _parse_answer(*row)
            if answer.answer_id in answers:
                raise ValueError("The id occurs twice.")
        except (TypeError, ValueError) as error:
            raise ValueError(f"answer {row[0]}: {error}") from error
        answers[answer.answer_id] = answer
    return list(answers.values())


def _parse_answer(
    answer_id: str | None,
    contract_id: str | None,
    contract_title: str | None,
    clause_type: str | None,
    confidence: float | None,
    start: int | None,
    end: int | None,
    text: str | None,
) -> Answer:
    if not answer_id or not contract_id or not clause_type or confidence is None:
        raise ValueError("The id, the contract, the clause type or the confidence is missing.")
    if contract_title is None:
        raise ValueError(f"There is no contract {contract_id}.")
    return Answer(
        answer_id=answer_id,
        contract_id=contract_id,
        contract_title=contract_title,
        clause_type=clause_type,
        confidence=confidence,
        passage=parse_passage(start, end, text),
    )


def parse_passages(rows: Iterable[tuple[Any, ...]]) -> list[tuple[Question, Passage | None]]:
    """Return the questions and passages in the rows of `LIST_PASSAGES`.

    Raises:
        ValueError: If a row has no question or an impossible passage. It gives the row's number.
    """
    passages = []
    for number, (contract_id, clause_type, *passage) in enumerate(rows, start=1):
        try:
            if not contract_id or not clause_type:
                raise ValueError("The contract or the clause type is missing.")
            passages.append((Question(contract_id, clause_type), parse_passage(*passage)))
        except (TypeError, ValueError) as error:
            raise ValueError(f"row {number}: {error}") from error
    return passages


def parse_labels(rows: Iterable[tuple[Any, ...]]) -> list[tuple[Question, Passage]]:
    """Return the labels in the rows of `LIST_PASSAGES`. Unlike an answer, each has a passage.

    Raises:
        ValueError: If a row is not a possible label. It gives the row's number.
    """
    labels = []
    for number, (question, passage) in enumerate(parse_passages(rows), start=1):
        if passage is None:
            raise ValueError(f"row {number}: a label needs a passage.")
        labels.append((question, passage))
    return labels


def parse_passage(start: int | None, end: int | None, text: str | None) -> Passage | None:
    """Return the passage of a row, `None` if the row has none.

    Raises:
        ValueError: If only a part of the passage is there or the parts do not fit together.
    """
    if start is None and end is None and text is None:
        return None
    if start is None or end is None or text is None:
        raise ValueError("Start, end and text must be all there or all missing.")
    return Passage(text=text, start=start, end=end)
