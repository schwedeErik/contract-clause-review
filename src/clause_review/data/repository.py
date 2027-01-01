"""What the page needs from a source of contracts and answers."""

from typing import Protocol

from clause_review.domain.answers import Answer, Contract, Passage
from clause_review.domain.scoring import Question


class RepositoryError(Exception):
    """A source cannot be read or has content that cannot be right."""


class ReviewRepository(Protocol):
    """A source of contracts, of the answers a model gave about them, and of the expert labels.

    The server calls it from several threads at once.
    """

    def list_answers(self) -> list[Answer]:
        """Return all answers, without reading any contract text.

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
