"""Invented data that several tests load."""

from collections.abc import Callable, Sequence
from pathlib import Path

import duckdb
import pytest

from clause_review.data.parquet import write_contracts, write_labels
from clause_review.domain.answers import Contract, Passage
from clause_review.domain.labels import Label

type WriteAnswers = Callable[[Sequence[tuple[object, ...]]], None]

LAW = "governed by the laws of Ireland"
# One character in Python, but two in systems that count in UTF-16, and four bytes in UTF-8.
BEFORE = "§ 1 “Café” – Übergabe 𝒜 😀\r\n\tIt's `here` \\n 100 %. "  # noqa: RUF001


@pytest.fixture
def data_folder(tmp_path: Path, write_answers: WriteAnswers) -> Path:
    """A folder with the three Parquet files, with text that is easy to damage."""
    long_text = BEFORE + LAW + " ü" * 150_000
    law = Passage(LAW, len(BEFORE), len(BEFORE) + len(LAW))
    write_contracts(
        tmp_path / "contracts.parquet",
        [Contract("a", "Long § contract", long_text), Contract("b", "Short", "No clauses.")],
    )
    write_labels(tmp_path / "labels.parquet", [Label("a", "Governing Law", law)])
    write_answers(
        [
            ("1", "a", "Governing Law", 0.1 + 0.2, law.start, law.end, law.text),
            ("2", "b", "Governing Law", 1 / 3, None, None, None),
        ],
    )
    return tmp_path


@pytest.fixture
def write_answers(tmp_path: Path) -> WriteAnswers:
    """Replaces the file with the answers."""

    def write(rows: Sequence[tuple[object, ...]]) -> None:
        with duckdb.connect() as connection:
            connection.execute(
                "CREATE TABLE answers (answer_id TEXT, contract_id TEXT, clause_type TEXT, "
                'confidence DOUBLE, "start" BIGINT, "end" BIGINT, "text" TEXT)'
            )
            for row in rows:
                connection.execute("INSERT INTO answers VALUES (?, ?, ?, ?, ?, ?, ?)", row)
            connection.execute(f"COPY answers TO '{tmp_path / 'answers.parquet'}' (FORMAT parquet)")

    return write
