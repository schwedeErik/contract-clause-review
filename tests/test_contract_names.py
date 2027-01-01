"""Checks the names that were written by hand against the contracts they belong to."""

import re
from pathlib import Path

import duckdb
import pytest

from clause_review.data.contract_names import contract_names

CONTRACTS = Path(__file__).parent.parent / "data" / "contracts.parquet"
# What may follow the company in a title and is left out of the name.
LEGAL_FORMS = {"", "co", "coct", "coltd", "company", "corp", "corporation", "inc", "incorporated"}
LEGAL_FORMS |= {"llc", "ltd", "nv"}


def letters(text: str) -> str:
    """Return the letters and digits alone, because the titles have no spaces and few capitals."""
    return re.sub(r"[^a-z0-9]", "", text.lower())


@pytest.fixture(scope="module")
def texts() -> dict[str, str]:
    """Return the text of each committed contract, by its title."""
    return dict(duckdb.read_parquet(str(CONTRACTS)).project("title, text").fetchall())


def test_every_committed_contract_has_a_name_of_its_own(texts: dict[str, str]) -> None:
    names = contract_names()

    assert names.keys() == texts.keys()
    assert len(set(names.values())) == len(names) == 102


def test_the_names_invent_nothing(texts: dict[str, str]) -> None:
    for title, name in contract_names().items():
        company, kind, exhibit = re.fullmatch(  # type: ignore[union-attr]  # None fails the test.
            r"(.+?): (.+?)(?:, exhibit (.+))?", name
        ).groups()
        # The company ends at the date in the name of a file, and at a dash in the other titles.
        filed_by = letters(re.split(r"_\d{2}_\d{2}_\d{4}|_\d{8}_| - ", title)[0])

        assert filed_by.startswith(letters(company)), name
        assert filed_by.removeprefix(letters(company)) in LEGAL_FORMS, name
        assert letters(kind) in letters(title) or letters(kind) in letters(texts[title]), name
        assert exhibit is None or f"EX-{exhibit}_" in title, name
