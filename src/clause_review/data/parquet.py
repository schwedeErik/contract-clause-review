"""Writes contracts, labels and answers as Parquet files, and reads the contracts."""

from collections.abc import Sequence
from pathlib import Path

import duckdb

from clause_review.domain.answers import Answer, Contract
from clause_review.domain.labels import Label


def write_contracts(path: Path, contracts: Sequence[Contract]) -> None:
    """Write one row per contract."""
    _write(
        path,
        "contract_id VARCHAR, title VARCHAR, text VARCHAR",
        [(contract.contract_id, contract.title, contract.text) for contract in contracts],
    )


def write_labels(path: Path, labels: Sequence[Label]) -> None:
    """Write one row per label. `start` and `end` are Python string indexes, `end` exclusive."""
    _write(
        path,
        'contract_id VARCHAR, clause_type VARCHAR, "start" BIGINT, "end" BIGINT, text VARCHAR',
        [
            (
                label.contract_id,
                label.clause_type,
                label.passage.start,
                label.passage.end,
                label.passage.text,
            )
            for label in labels
        ],
    )


def write_answers(path: Path, answers: Sequence[Answer]) -> None:
    """Write one row per answer. "No clause found" has neither `start` nor `end` nor `text`."""
    _write(
        path,
        "answer_id VARCHAR, contract_id VARCHAR, clause_type VARCHAR, confidence DOUBLE, "
        '"start" BIGINT, "end" BIGINT, text VARCHAR',
        [
            (
                answer.answer_id,
                answer.contract_id,
                answer.clause_type,
                answer.confidence,
                *(
                    (answer.passage.start, answer.passage.end, answer.passage.text)
                    if answer.passage
                    else (None, None, None)
                ),
            )
            for answer in answers
        ],
    )


def read_contracts(path: Path) -> list[Contract]:
    """Return all contracts, sorted by id.

    Raises:
        duckdb.Error: If the file is missing or has other columns.
    """
    with duckdb.connect() as connection:
        rows = connection.execute(
            "SELECT contract_id, title, text FROM read_parquet(?) ORDER BY contract_id", [str(path)]
        ).fetchall()
    return [Contract(*row) for row in rows]


def _write(path: Path, columns: str, rows: Sequence[tuple[str | int | float | None, ...]]) -> None:
    if not rows:
        raise ValueError(f"There are no rows for {path}.")
    placeholders = ", ".join("?" for _ in rows[0])
    path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect() as connection:
        connection.execute(f"CREATE TABLE rows ({columns})")
        connection.executemany(f"INSERT INTO rows VALUES ({placeholders})", rows)
        connection.table("rows").write_parquet(str(path), compression="zstd")
