"""One made-up contract with made-up answers, so the app runs without any download."""

from importlib.resources import files

from clause_review.domain.answers import Answer, Contract, Passage

_CONTRACT_ID = "sample"
_CONTRACT_TITLE = "Software Support Agreement"

# Clause type, confidence and quoted passage. None of this comes from a model.
_SAMPLE_ANSWERS: tuple[tuple[str, float, str | None], ...] = (
    ("Expiration Date", 0.94, "ends on 28 February 2027"),
    ("Governing Law", 0.98, "governed by the laws of Ireland"),
    (
        "Cap On Liability",
        0.61,
        "each party's total liability under this Agreement is limited to the fees paid in the "
        "twelve months before the claim",
    ),
    ("Change Of Control", 0.83, None),
)


class SampleRepository:
    """Reads the sample contract that ships with the package."""

    def list_answers(self) -> list[Answer]:
        """Return all sample answers."""
        text = _read_text()
        return [
            Answer(
                answer_id=f"{_CONTRACT_ID}-{number}",
                contract_id=_CONTRACT_ID,
                contract_title=_CONTRACT_TITLE,
                clause_type=clause_type,
                confidence=confidence,
                passage=None if quote is None else _locate(text, quote),
            )
            for number, (clause_type, confidence, quote) in enumerate(_SAMPLE_ANSWERS, start=1)
        ]

    def get_contract(self, contract_id: str) -> Contract:
        """Return a contract with its full text.

        Raises:
            KeyError: If there is no such contract.
        """
        if contract_id != _CONTRACT_ID:
            raise KeyError(contract_id)
        return Contract(contract_id=_CONTRACT_ID, title=_CONTRACT_TITLE, text=_read_text())


def _read_text() -> str:
    return files("clause_review.data").joinpath("sample_contract.txt").read_text(encoding="utf-8")


def _locate(text: str, quote: str) -> Passage:
    start = text.index(quote)
    return Passage(text=quote, start=start, end=start + len(quote))
