import pytest

from clause_review.domain.answers import Answer, Passage
from clause_review.domain.triage import (
    Counts,
    count_by_clause_type,
    is_uncertain,
    median_confidences,
)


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


def test_medians_are_those_of_the_passages_and_the_lowest_is_first() -> None:
    answers = [
        answer("None", 0.1, found=False),
        answer("High", 0.9, found=True),
        answer("Low", 0.2, found=True),
        answer("Low", 0.4, found=True),
        answer("Low", 1.0, found=False),
        answer("Zero", 0.0, found=True),
    ]

    medians = median_confidences(answers)

    assert list(medians) == ["Zero", "Low", "High", "None"]
    assert medians["Low"] == pytest.approx(0.3)
    assert medians["None"] is None
