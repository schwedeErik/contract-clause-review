"""Invented contracts, answers and labels that several tests load."""

import threading
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path

import duckdb
import pytest
from databricks import sql

from clause_review.data.parquet import write_answers, write_contracts, write_labels
from clause_review.data.parquet_repository import ParquetRepository
from clause_review.domain.answers import Answer, Contract, Passage
from clause_review.domain.labels import CLAUSE_TYPES, Label
from clause_review.domain.scoring import Outcome, Question, judge_all, question_of
from tests.fake_databricks import FakeWarehouse

CONTRACTS = 102
# The length of the longest real contract.
LONGEST_TEXT = 300_768

type WriteAnswers = Callable[[Sequence[tuple[object, ...]]], None]

LAW = "governed by the laws of Ireland"
# One character in Python, but two in systems that count in UTF-16, and four bytes in UTF-8.
BEFORE = "§ 1 “Café” – Übergabe 𝒜 😀\r\n\tIt's `here` \\n 100 %. "  # noqa: RUF001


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


@pytest.fixture(scope="session")
def outcomes(repository: ParquetRepository, answers: dict[str, Answer]) -> dict[Question, Outcome]:
    """Say of each answer whether it is right. Every kind of error occurs."""
    return judge_all(
        ((question_of(answer), answer.passage) for answer in answers.values()),
        repository.list_labels(),
    )


@pytest.fixture
def warehouse(monkeypatch: pytest.MonkeyPatch, data_folder: Path) -> Iterator[FakeWarehouse]:
    """Replace Databricks with an imitation that holds the invented data."""
    warehouse = FakeWarehouse(data_folder)
    monkeypatch.setattr(sql, "connect", warehouse.connect)
    yield warehouse
    # Let the background threads end before the next test.
    warehouse.answers.set()
    for thread in threading.enumerate():
        if thread.name.startswith("databricks-"):
            thread.join(timeout=10)


@pytest.fixture
def upload_folder(tmp_path: Path, write_answer_rows: WriteAnswers) -> Path:
    """A folder with the three Parquet files, with text that is easy to damage."""
    long_text = BEFORE + LAW + " ü" * 150_000
    law = Passage(LAW, len(BEFORE), len(BEFORE) + len(LAW))
    write_contracts(
        tmp_path / "contracts.parquet",
        [Contract("a", "Long § contract", long_text), Contract("b", "Short", "No clauses.")],
    )
    write_labels(tmp_path / "labels.parquet", [Label("a", "Governing Law", law)])
    write_answer_rows(
        [
            ("1", "a", "Governing Law", 0.1 + 0.2, law.start, law.end, law.text),
            ("2", "b", "Governing Law", 1 / 3, None, None, None),
        ],
    )
    return tmp_path


@pytest.fixture
def write_answer_rows(tmp_path: Path) -> WriteAnswers:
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


def write_invented_data(folder: Path) -> None:
    """Write contracts, answers and labels. The first contract is the longest.

    The experts marked most clauses, and some other passages. So there are answers of every kind.
    """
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
    write_labels(
        folder / "labels.parquet",
        [
            Label(contract.contract_id, clause_type, passage)
            for contract_number, contract in enumerate(contracts, start=1)
            for number, clause_type in enumerate(CLAUSE_TYPES)
            if (contract_number * 3 + number) % 5
            for passage in _marked(
                contract, _clause(contract, contract_number, clause_type), contract_number + number
            )
        ],
    )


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


def _clause(contract: Contract, contract_number: int, clause_type: str) -> Passage:
    quote = _sentence(contract_number, clause_type)
    start = contract.text.index(quote)
    return Passage(quote, start, start + len(quote))


def _marked(contract: Contract, clause: Passage, number: int) -> list[Passage]:
    """Return what the experts marked: usually the clause."""
    match number % 9:
        case 1:
            return [_part(contract, clause.start - 41, clause.start - 1)]
        case 2:
            return [clause, _part(contract, 0, len("INVENTED CONTRACT"))]
        case 3:
            # The clause is less than half of it, so the answer is wrong although it is inside.
            return [_part(contract, clause.start - 200, clause.end)]
        case _:
            return [clause]


def _part(contract: Contract, start: int, end: int) -> Passage:
    return Passage(contract.text[start:end], start, end)


def _answer(contract: Contract, number: int, clause_type: str) -> Answer:
    contract_number = int(contract.contract_id.rpartition("-")[2])
    found = (contract_number + number) % 4 != 0
    return Answer(
        answer_id=f"{contract.contract_id}-{number}",
        contract_id=contract.contract_id,
        contract_title=contract.title,
        clause_type=clause_type,
        # Different for every answer, so the order of the list is known.
        confidence=((contract_number * 8 + number) * 509 % 816) / 816,
        passage=_clause(contract, contract_number, clause_type) if found else None,
    )
