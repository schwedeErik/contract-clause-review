"""A model's answers and the passages they come from."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Passage:
    """A piece of a contract, with its position in the full text.

    `start` is the index of the first character, `end` the index after the last one.
    """

    text: str
    start: int
    end: int

    def __post_init__(self) -> None:
        """Reject positions that cannot belong to the text."""
        if not self.text:
            raise ValueError("A passage needs text.")
        if self.start < 0 or self.end - self.start != len(self.text):
            raise ValueError(
                f"Position {self.start}-{self.end} does not fit {len(self.text)} characters."
            )


@dataclass(frozen=True, slots=True)
class Contract:
    """A contract with its full text."""

    contract_id: str
    title: str
    text: str


@dataclass(frozen=True, slots=True)
class Answer:
    """What the model said about one clause type in one contract.

    `passage` is `None` if the model found no such clause. `confidence` is between 0 and 1 and
    belongs to the answer as given, so it also applies to "no clause found".
    """

    answer_id: str
    contract_id: str
    contract_title: str
    clause_type: str
    confidence: float
    passage: Passage | None

    def __post_init__(self) -> None:
        """Reject a confidence that is not a share."""
        if not 0 <= self.confidence <= 1:
            raise ValueError(f"Confidence must be between 0 and 1, got {self.confidence}.")


@dataclass(frozen=True, slots=True)
class MarkedText:
    """A contract text cut into the part before, inside and after a passage."""

    before: str
    marked: str
    after: str


def mark_passage(contract_text: str, passage: Passage) -> MarkedText:
    """Cut a contract text around a passage.

    Raises:
        ValueError: If the contract does not contain the passage at its position. Showing a
            different passage than the model meant would mislead the reviewer.
    """
    if contract_text[passage.start : passage.end] != passage.text:
        raise ValueError(
            f"The contract text at {passage.start}-{passage.end} is not the passage's text."
        )
    return MarkedText(
        before=contract_text[: passage.start],
        marked=passage.text,
        after=contract_text[passage.end :],
    )
