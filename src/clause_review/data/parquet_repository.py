"""Reads contracts, answers and expert labels from the Parquet files in a folder."""

from pathlib import Path

from clause_review.data.rows import DataFileError, parse_passage, read_rows
from clause_review.data.scoring_input import read_labels
from clause_review.domain.answers import Answer, Contract, Passage
from clause_review.domain.scoring import Question

# A left join, so an answer about a contract that is not there is noticed and not left out.
# Parquet stores each column on its own, so this does not read the contract texts.
_LIST_ANSWERS = """
    SELECT
        answer_id, answers.contract_id, contracts.title, clause_type, confidence,
        "start", "end", answers.text
    FROM read_parquet($file1) AS answers
    LEFT JOIN read_parquet($file2) AS contracts USING (contract_id)
    ORDER BY answer_id
"""
_GET_CONTRACT = "SELECT title, text FROM read_parquet($file1) WHERE contract_id = $contract_id"


class ParquetRepository:
    """A `ReviewRepository` over `contracts.parquet`, `answers.parquet` and `labels.parquet`."""

    def __init__(self, folder: Path) -> None:
        """Remember the folder. The files are opened for each call and never kept in memory."""
        self._contracts = folder / "contracts.parquet"
        self._answers = folder / "answers.parquet"
        self._labels = folder / "labels.parquet"

    def list_answers(self) -> list[Answer]:
        """Return all answers, sorted by id, without reading any contract text.

        Raises:
            DataFileError: If a file cannot be read or a row is not a possible answer.
        """
        answers: dict[str, Answer] = {}
        for row in read_rows(_LIST_ANSWERS, self._answers, self._contracts):
            try:
                answer = _parse_answer(*row)
                if answer.answer_id in answers:
                    raise ValueError("The id occurs twice.")
            except ValueError as error:
                raise DataFileError(f"{self._answers}, answer {row[0]}: {error}") from error
            answers[answer.answer_id] = answer
        return list(answers.values())

    def list_labels(self) -> list[tuple[Question, Passage]]:
        """Return all passages the experts marked, with the question each one belongs to.

        Raises:
            DataFileError: If the file cannot be read or a row is not a possible label.
        """
        return read_labels(self._labels)

    def get_contract(self, contract_id: str) -> Contract:
        """Return a contract with its full text.

        Raises:
            KeyError: If there is no such contract.
            DataFileError: If the file cannot be read.
        """
        rows = read_rows(_GET_CONTRACT, self._contracts, contract_id=contract_id)
        if not rows:
            raise KeyError(contract_id)
        title, text = rows[0]
        return Contract(contract_id=contract_id, title=title, text=text)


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
