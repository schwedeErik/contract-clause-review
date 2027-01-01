"""Reads contracts, answers and expert labels from the Parquet files in a folder."""

from pathlib import Path

from clause_review.data.repository import Source
from clause_review.data.rows import LIST_ANSWERS, DataFileError, parse_answers, read_rows
from clause_review.data.scoring_input import read_labels
from clause_review.domain.answers import Answer, Contract, Passage
from clause_review.domain.scoring import Question

_LIST_ANSWERS = LIST_ANSWERS.format(
    answers="read_parquet($file1)", contracts="read_parquet($file2)"
)
_GET_CONTRACT = "SELECT title, text FROM read_parquet($file1) WHERE contract_id = $contract_id"
_CONTRACT_DIGESTS = "SELECT contract_id, sha256(text) FROM read_parquet($file1)"


class ParquetRepository:
    """Reads `contracts.parquet`, `answers.parquet` and `labels.parquet`.

    It is a `PageRepository`, and a `ComparableRepository` for the comparison with Databricks.
    """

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
        rows = read_rows(_LIST_ANSWERS, self._answers, self._contracts)
        try:
            return parse_answers(rows)
        except ValueError as error:
            raise DataFileError(f"{self._answers}, {error}") from error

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

    def contract_digests(self) -> dict[str, str]:
        """Return the SHA-256 of each contract's text in UTF-8, in hexadecimal, by contract id.

        Raises:
            DataFileError: If the file cannot be read.
        """
        return dict(read_rows(_CONTRACT_DIGESTS, self._contracts))

    def source(self) -> Source:
        """Return that the files are the only source."""
        return Source.FILES

    def prepare(self) -> None:
        """Do nothing, because files are always ready."""
