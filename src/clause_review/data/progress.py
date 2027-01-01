"""Keeps the finished answers of a long run, so that an interrupted run can go on."""

from pathlib import Path
from types import TracebackType
from typing import Self

import duckdb

from clause_review.domain.answers import Answer, Passage

_COLUMNS = 'answer_id, contract_id, contract_title, clause_type, confidence, "start", "end", "text"'


class Progress:
    """The finished answers of one run, in a DuckDB file.

    DuckDB writes each answer to the disk before `save` returns, and lets only one process open
    the file. Runs with different ids can share a file without seeing each other's answers.
    """

    def __init__(self, path: Path, run_id: str) -> None:
        """Open the file, or create it.

        Raises:
            duckdb.Error: If another process uses the file or if it is not a DuckDB file.
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        self._run_id = run_id
        self._connection = duckdb.connect(str(path))
        self._connection.execute(
            "CREATE TABLE IF NOT EXISTS answers (run_id VARCHAR, answer_id VARCHAR, "
            "contract_id VARCHAR, contract_title VARCHAR, clause_type VARCHAR, "
            'confidence DOUBLE, "start" BIGINT, "end" BIGINT, "text" VARCHAR, '
            "PRIMARY KEY (run_id, contract_id, clause_type))"
        )

    def __enter__(self) -> Self:
        """Return the opened file."""
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        """Close the file, also after an error."""
        self._connection.close()

    def load(self) -> list[Answer]:
        """Return the answers that this run has already saved."""
        rows = self._connection.execute(
            f"SELECT {_COLUMNS} FROM answers WHERE run_id = ?", [self._run_id]
        ).fetchall()
        return [_to_answer(*row) for row in rows]

    def save(self, answer: Answer) -> None:
        """Keep one answer.

        Raises:
            duckdb.ConstraintException: If the run already has an answer to this question.
        """
        passage = answer.passage
        self._connection.execute(
            f"INSERT INTO answers (run_id, {_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                self._run_id,
                answer.answer_id,
                answer.contract_id,
                answer.contract_title,
                answer.clause_type,
                answer.confidence,
                passage.start if passage else None,
                passage.end if passage else None,
                passage.text if passage else None,
            ],
        )


def _to_answer(
    answer_id: str,
    contract_id: str,
    contract_title: str,
    clause_type: str,
    confidence: float,
    start: int,
    end: int,
    text: str | None,
) -> Answer:
    passage = None if text is None else Passage(text, start, end)
    return Answer(answer_id, contract_id, contract_title, clause_type, confidence, passage)
