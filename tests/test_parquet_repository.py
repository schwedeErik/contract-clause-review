from collections.abc import Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import duckdb
import pytest

from clause_review.data.parquet import write_contracts, write_labels
from clause_review.data.parquet_repository import ParquetRepository
from clause_review.data.repository import RepositoryError, ReviewRepository
from clause_review.domain.answers import Answer, Contract, Passage
from clause_review.domain.labels import Label
from clause_review.domain.scoring import Question

type Row = tuple[object, ...]

CONTRACT = Contract("a", "Müller Supply", "🖋 Governed by the laws of Ireland.")
FOUND: Row = ("a-law", "a", "Governing Law", 0.9, 2, 34, "Governed by the laws of Ireland.")
NOT_FOUND: Row = ("a-cap", "a", "Cap On Liability", 0.4, None, None, None)


def write(folder: Path, rows: Sequence[Row]) -> ReviewRepository:
    write_contracts(folder / "contracts.parquet", [CONTRACT])
    with duckdb.connect() as connection:
        connection.execute(
            "CREATE TABLE answers (answer_id TEXT, contract_id TEXT, clause_type TEXT, "
            'confidence DOUBLE, "start" BIGINT, "end" BIGINT, "text" TEXT)'
        )
        connection.executemany("INSERT INTO answers VALUES (?, ?, ?, ?, ?, ?, ?)", rows)
        connection.table("answers").write_parquet(str(folder / "answers.parquet"))
    return ParquetRepository(folder)


def test_answers_come_with_the_title_of_their_contract(tmp_path: Path) -> None:
    assert write(tmp_path, [FOUND, NOT_FOUND]).list_answers() == [
        Answer("a-cap", "a", "Müller Supply", "Cap On Liability", 0.4, None),
        Answer(
            "a-law",
            "a",
            "Müller Supply",
            "Governing Law",
            0.9,
            Passage("Governed by the laws of Ireland.", 2, 34),
        ),
    ]


def test_contract_comes_with_its_text(tmp_path: Path) -> None:
    assert write(tmp_path, [FOUND]).get_contract("a") == CONTRACT


def test_unknown_contract_is_an_error(tmp_path: Path) -> None:
    with pytest.raises(KeyError, match="other"):
        write(tmp_path, [FOUND]).get_contract("other")


@pytest.mark.parametrize(
    ("row", "problem"),
    [
        (("x", "b", "Governing Law", 0.9, None, None, None), "no contract b"),
        (("x", "a", None, 0.9, None, None, None), "is missing"),
        (("x", "a", "Governing Law", None, None, None, None), "is missing"),
        (("x", "a", "Governing Law", 1.5, None, None, None), "between 0 and 1"),
        (("x", "a", "Governing Law", 0.9, 2, 34, None), "all there or all missing"),
        (("x", "a", "Governing Law", 0.9, 2, 30, "Ireland"), "does not fit"),
        (("a-law", "a", "Renewal Term", 0.9, None, None, None), "occurs twice"),
    ],
)
def test_impossible_answer_is_named(tmp_path: Path, row: Row, problem: str) -> None:
    repository = write(tmp_path, [FOUND, row])

    with pytest.raises(RepositoryError, match=rf"answer {row[0]}: .*{problem}"):
        repository.list_answers()


def test_missing_file_is_named(tmp_path: Path) -> None:
    repository = ParquetRepository(tmp_path)

    with pytest.raises(RepositoryError, match=r"no file .*answers\.parquet"):
        repository.list_answers()
    with pytest.raises(RepositoryError, match=r"no file .*contracts\.parquet"):
        repository.get_contract("a")


def test_several_threads_read_at_once(repository: ParquetRepository) -> None:
    ids = [f"invented-{number:03}" for number in range(1, 41)]

    with ThreadPoolExecutor(max_workers=8) as pool:
        contracts = list(pool.map(repository.get_contract, ids))

    assert [contract.contract_id for contract in contracts] == ids
    assert all(
        contract.text.startswith(f"INVENTED CONTRACT {number} ")
        for number, contract in enumerate(contracts, start=1)
    )


def test_labels_come_with_their_question(tmp_path: Path) -> None:
    repository = write(tmp_path, [FOUND])
    passage = Passage("Governed by the laws of Ireland.", 2, 34)
    write_labels(tmp_path / "labels.parquet", [Label("a", "Governing Law", passage)])

    assert repository.list_labels() == [(Question("a", "Governing Law"), passage)]


def test_missing_labels_are_reported(tmp_path: Path) -> None:
    with pytest.raises(RepositoryError, match=r"There is no file .*labels\.parquet"):
        write(tmp_path, [FOUND]).list_labels()
