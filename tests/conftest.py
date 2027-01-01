"""Invented contracts and answers, in as many files and rows as the real ones."""

from collections.abc import Sequence
from pathlib import Path

import duckdb
import pytest

from clause_review.data.parquet import write_contracts
from clause_review.data.parquet_repository import ParquetRepository
from clause_review.domain.answers import Answer, Contract, Passage
from clause_review.domain.labels import CLAUSE_TYPES

CONTRACTS = 102
# The length of the longest real contract.
LONGEST_TEXT = 300_768


@pytest.fixture(scope="session")
def data_folder(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Return a folder with one answer for each of 102 invented contracts and 8 clause types."""
    folder = tmp_path_factory.mktemp("data")
    write_invented_data(folder)
    return folder


@pytest.fixture(scope="session")
def repository(data_folder: Path) -> ParquetRepository:
    return ParquetRepository(data_folder)


@pytest.fixture(scope="session")
def answers(repository: ParquetRepository) -> dict[str, Answer]:
    return {answer.answer_id: answer for answer in repository.list_answers()}


def write_invented_data(folder: Path) -> None:
    """Write `contracts.parquet` and `answers.parquet`. The first contract is the longest."""
    contracts = [_contract(number) for number in range(1, CONTRACTS + 1)]
    write_contracts(folder / "contracts.parquet", contracts)
    write_answers(
        folder / "answers.parquet",
        [
            _answer(contract, number, clause_type)
            for contract in contracts
            for number, clause_type in enumerate(CLAUSE_TYPES)
        ],
    )


def write_answers(path: Path, answers: Sequence[Answer]) -> None:
    rows = [
        (
            answer.answer_id,
            answer.contract_id,
            answer.clause_type,
            answer.confidence,
            answer.passage and answer.passage.start,
            answer.passage and answer.passage.end,
            answer.passage and answer.passage.text,
        )
        for answer in answers
    ]
    with duckdb.connect() as connection:
        connection.execute(
            "CREATE TABLE answers (answer_id TEXT, contract_id TEXT, clause_type TEXT, "
            'confidence DOUBLE, "start" BIGINT, "end" BIGINT, "text" TEXT)'
        )
        connection.executemany("INSERT INTO answers VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        connection.table("answers").write_parquet(str(path))


def _contract(number: int) -> Contract:
    # The emoji is one character in Python and two in JavaScript.
    parts = [f"INVENTED CONTRACT {number} 🖋\n"]
    length = LONGEST_TEXT if number == 1 else 26_000
    clauses = [_sentence(number, clause_type) for clause_type in CLAUSE_TYPES]
    filler = "The parties meet twice a year and keep a written record of each meeting. " * 5
    share = (length - sum(map(len, clauses))) // len(clauses)
    for clause in clauses:
        parts.append((filler * (share // len(filler) + 1))[:share])
        parts.append(f"\n{clause}\n")
    return Contract(f"invented-{number:03}", f"Invented contract {number:03}", "".join(parts))


def _sentence(number: int, clause_type: str) -> str:
    return f"{clause_type}: what contract {number} says about it."


def _answer(contract: Contract, number: int, clause_type: str) -> Answer:
    contract_number = int(contract.contract_id.rpartition("-")[2])
    quote = _sentence(contract_number, clause_type)
    start = contract.text.index(quote)
    found = (contract_number + number) % 4 != 0
    return Answer(
        answer_id=f"{contract.contract_id}-{number}",
        contract_id=contract.contract_id,
        contract_title=contract.title,
        clause_type=clause_type,
        # Different for every answer, so the order of the list is known.
        confidence=((contract_number * 8 + number) * 509 % 816) / 816,
        passage=Passage(quote, start, start + len(quote)) if found else None,
    )
