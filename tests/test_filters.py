from itertools import product

import pytest

from clause_review.domain.answers import Answer
from clause_review.domain.scoring import Outcome, Question, question_of
from clause_review.ui.filters import Filters, Result, compared_result, read_link, review_link

CLAUSE_TYPES = ["Governing Law", "Cap On Liability"]
CONTRACT_IDS = ["cuad-test-001", "a & b"]
ANSWER = Answer("1", "a & b", "Title", "Governing Law", 0.9, None)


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


def test_result_filters_accept_the_right_answers(
    answers: dict[str, Answer], outcomes: dict[Question, Outcome]
) -> None:
    def accepted(result: Result) -> list[Answer]:
        filters = Filters(result=result)
        return [a for a in answers.values() if filters.accept(a, outcomes[question_of(a)])]

    def with_outcome(*wanted: Outcome) -> list[Answer]:
        return [answer for answer in answers.values() if outcomes[question_of(answer)] in wanted]

    assert accepted(Result.NOT_FOUND) == [a for a in answers.values() if a.passage is None]
    assert accepted(Result.UNCERTAIN) == [a for a in answers.values() if a.confidence < 0.5]
    assert accepted(Result.FALSE_FIND) == with_outcome(Outcome.FALSE_FIND)
    assert accepted(Result.WRONG_PASSAGE) == with_outcome(Outcome.WRONG_PASSAGE)
    assert accepted(Result.MISSED_CLAUSE) == with_outcome(Outcome.MISSED_CLAUSE)
    assert accepted(Result.RIGHT) == with_outcome(Outcome.RIGHT_PASSAGE, Outcome.RIGHT_NO_CLAUSE)
    assert all(accepted(result) for result in Result)


def test_each_answer_has_one_kind_in_the_comparison_with_the_experts() -> None:
    compared = [result for result in Result if result.needs_experts]

    assert {compared_result(outcome) for outcome in Outcome} == set(compared)
    for outcome, result in product(Outcome, compared):
        assert (compared_result(outcome) is Result.RIGHT) == outcome.is_right
        assert Filters(result=result).accept(ANSWER, outcome) == (
            compared_result(outcome) is result
        )


def test_the_limit_includes_the_answer_that_it_was_made_for(answers: dict[str, Answer]) -> None:
    ordered = sorted(answers.values(), key=lambda answer: answer.confidence)

    for number in (1, 204, 816):
        filters = Filters(up_to=ordered[number - 1].confidence)
        assert sum(filters.accept(a, Outcome.FALSE_FIND) for a in ordered) == number


def test_the_list_gets_the_same_filters() -> None:
    assert Filters(result=Result.UNCERTAIN).grid_model() == {
        "confidence": {"filterType": "number", "type": "lessThan", "filter": 0.5}
    }
    assert Filters("Governing Law", "c", Result.NOT_FOUND).grid_model() == {
        "clause_type": {"filterType": "text", "type": "equals", "filter": "Governing Law"},
        "contract_id": {"filterType": "text", "type": "equals", "filter": "c"},
        "answer": {"filterType": "text", "type": "equals", "filter": "No clause found"},
    }
    assert Filters(result=Result.WRONG_PASSAGE).grid_model() == {
        "compared": {"filterType": "text", "type": "equals", "filter": "wrong-passage"}
    }
    below = {"filterType": "number", "type": "lessThan", "filter": 0.5}
    up_to = {"filterType": "number", "type": "lessThanOrEqual", "filter": 0.7}
    assert Filters(up_to=0.7).grid_model() == {"confidence": up_to}
    assert Filters(result=Result.UNCERTAIN, up_to=0.7).grid_model() == {
        "confidence": {"filterType": "number", "operator": "AND", "conditions": [below, up_to]}
    }
