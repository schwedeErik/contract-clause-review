"""What the page needs from the data, and what a source of data has to offer."""

from enum import Enum, auto
from typing import Protocol

from clause_review.domain.answers import Answer, Contract, Passage
from clause_review.domain.scoring import Question


class RepositoryError(Exception):
    """A source cannot be read or has content that cannot be right."""


class Source(Enum):
    """Where contracts are read from at the moment."""

    FILES = auto()
    """The Parquet files. Databricks is not set up, so this never changes."""

    STARTING = auto()
    """The Parquet files, until Databricks has answered for the first time."""

    DATABRICKS = auto()

    COPY = auto()
    """The Parquet files, because Databricks failed."""


class ReviewRepository(Protocol):
    """A source of contracts, of the answers a model gave about them, and of the expert labels.

    The server calls it from several threads at once.
    """

    def list_answers(self) -> list[Answer]:
        """Return all answers, sorted by id, without reading any contract text.

        Raises:
            RepositoryError: If the source cannot be read or an answer cannot be right.
        """
        ...

    def list_labels(self) -> list[tuple[Question, Passage]]:
        """Return all passages the experts marked, with the question each one belongs to.

        Raises:
            RepositoryError: If the source cannot be read or a label cannot be right.
        """
        ...

    def get_contract(self, contract_id: str) -> Contract:
        """Return a contract with its full text.

        Raises:
            KeyError: If there is no such contract.
            RepositoryError: If the source cannot be read.
        """
        ...


class ComparableRepository(ReviewRepository, Protocol):
    """A source that can show whether it holds the same data as another one."""

    def contract_digests(self) -> dict[str, str]:
        """Return the SHA-256 of each contract's text in UTF-8, in hexadecimal, by contract id.

        Raises:
            RepositoryError: If the source cannot be read.
        """
        ...


class PageRepository(ReviewRepository, Protocol):
    """What the page needs. Its answers stay the same while the app runs."""

    def source(self) -> Source:
        """Return where contracts are read from at the moment."""
        ...

    def prepare(self) -> None:
        """Begin with what the source needs before it can answer. Returns at once.

        The page calls it when somebody opens it.
        """
        ...
