import pytest

from clause_review.domain.answers import Answer, Passage
from clause_review.domain.triage import Counts, count_by_clause_type, is_uncertain


def answer(clause_type: str, confidence: float, found: bool) -> Answer:
    passage = Passage("text", 0, 4) if found else None
    return Answer("id", "c", "Title", clause_type, confidence, passage)


@pytest.mark.parametrize(("confidence", "uncertain"), [(0.1, True), (0.4999, True), (0.5, False)])
def test_an_answer_is_uncertain_if_the_others_together_weigh_more(
    confidence: float, uncertain: bool
) -> None:
    assert is_uncertain(answer("Law", confidence, found=True)) is uncertain
    assert is_uncertain(answer("Law", confidence, found=False)) is uncertain


def test_counts_per_clause_type_include_an_answer_that_is_both() -> None:
    answers = [
        answer("Law", 0.9, found=True),
        answer("Law", 0.3, found=True),
        answer("Law", 0.3, found=False),
        answer("Law", 0.9, found=False),
        answer("Term", 0.9, found=True),
    ]

    assert count_by_clause_type(answers) == {"Law": Counts(2, 2), "Term": Counts(0, 0)}
