from itertools import product

import pytest

from clause_review.domain.answers import Answer
from clause_review.ui.filters import Filters, Result, read_link, review_link

CLAUSE_TYPES = ["Governing Law", "Cap On Liability"]
CONTRACT_IDS = ["cuad-test-001", "a & b"]


@pytest.mark.parametrize(
    "filters",
    [
        Filters(*values)
        for values in product(
            [None, *CLAUSE_TYPES], [None, *CONTRACT_IDS], [None, *Result], [None, 0.0, 1 / 3, 1.0]
        )
        if values != (None, None, None, None)
    ],
)
def test_a_link_sets_the_filters_it_was_made_for(filters: Filters) -> None:
    path, _, query = review_link(filters).partition("?")

    assert path == "/review"
    assert read_link(f"?{query}", CLAUSE_TYPES, CONTRACT_IDS) == filters


@pytest.mark.parametrize(
    "search",
    [
        None,
        "",
        "?",
        "?clause=Unknown",
        "?contract=Unknown",
        "?result=",
        "?result=<b>&clause=%00",
        "?other=1",
        "?up-to=",
        "?up-to=half",
        "?up-to=nan",
        "?up-to=-0.1",
        "?up-to=1.1",
        "?up-to=inf",
    ],
)
def test_an_address_without_a_known_filter_sets_none(search: str | None) -> None:
    assert read_link(search, CLAUSE_TYPES, CONTRACT_IDS) is None


def test_an_unknown_value_does_not_disturb_the_other_filter() -> None:
    filters = read_link("?clause=Governing+Law&result=wrong", CLAUSE_TYPES, CONTRACT_IDS)

    assert filters == Filters(clause_type="Governing Law")


def test_result_filters_accept_the_right_answers(answers: dict[str, Answer]) -> None:
    not_found = [a for a in answers.values() if Filters(result=Result.NOT_FOUND).accept(a)]
    uncertain = [a for a in answers.values() if Filters(result=Result.UNCERTAIN).accept(a)]

    assert not_found == [answer for answer in answers.values() if answer.passage is None]
    assert uncertain == [answer for answer in answers.values() if answer.confidence < 0.5]


def test_the_limit_includes_the_answer_that_it_was_made_for(answers: dict[str, Answer]) -> None:
    ordered = sorted(answers.values(), key=lambda answer: answer.confidence)

    for number in (1, 204, 816):
        filters = Filters(up_to=ordered[number - 1].confidence)
        assert sum(filters.accept(answer) for answer in ordered) == number


def test_the_list_gets_the_same_filters() -> None:
    assert Filters(result=Result.UNCERTAIN).grid_model() == {
        "confidence": {"filterType": "number", "type": "lessThan", "filter": 0.5}
    }
    assert Filters("Governing Law", "c", Result.NOT_FOUND).grid_model() == {
        "clause_type": {"filterType": "text", "type": "equals", "filter": "Governing Law"},
        "contract_id": {"filterType": "text", "type": "equals", "filter": "c"},
        "answer": {"filterType": "text", "type": "equals", "filter": "No clause found"},
    }
    below = {"filterType": "number", "type": "lessThan", "filter": 0.5}
    up_to = {"filterType": "number", "type": "lessThanOrEqual", "filter": 0.7}
    assert Filters(up_to=0.7).grid_model() == {"confidence": up_to}
    assert Filters(result=Result.UNCERTAIN, up_to=0.7).grid_model() == {
        "confidence": {"filterType": "number", "operator": "AND", "conditions": [below, up_to]}
    }
