import pytest

from clause_review.domain.answers import Passage
from clause_review.domain.scoring import Outcome, judge
from clause_review.ui.comparison import verdict

TEXT = "Term: this contract ends on 1 May 2030. Renewal: it renews each year. Law: Ireland."


def passage(quote: str) -> Passage:
    start = TEXT.index(quote)
    return Passage(quote, start, start + len(quote))


TERM = passage("this contract ends on 1 May 2030")
RENEWAL = passage("it renews each year")
LAW = passage("Ireland")


@pytest.mark.parametrize(
    ("answer", "labels", "outcome", "sentence"),
    [
        (TERM, [TERM], Outcome.RIGHT_PASSAGE, "Right: the experts marked this clause too."),
        (
            TERM,
            [LAW, TERM, RENEWAL],
            Outcome.RIGHT_PASSAGE,
            "Right: this is one of 3 passages that the experts marked.",
        ),
        (
            None,
            [],
            Outcome.RIGHT_NO_CLAUSE,
            "Right: the model found nothing, and the experts marked nothing either.",
        ),
        (TERM, [], Outcome.FALSE_FIND, "Wrong: the experts marked no clause of this type."),
        (
            None,
            [TERM],
            Outcome.MISSED_CLAUSE,
            "Wrong: the model found nothing, but the experts marked a passage.",
        ),
        (
            None,
            [TERM, LAW],
            Outcome.MISSED_CLAUSE,
            "Wrong: the model found nothing, but the experts marked 2 passages.",
        ),
        (TERM, [LAW], Outcome.WRONG_PASSAGE, "Wrong: the experts marked another passage."),
        (
            TERM,
            [LAW, RENEWAL],
            Outcome.WRONG_PASSAGE,
            "Wrong: the experts marked 2 other passages.",
        ),
        (
            passage("1 May 2030"),
            [LAW, TERM],
            Outcome.WRONG_PASSAGE,
            "Wrong: it overlaps what the experts marked, but less than half of the words are the "
            "same.",
        ),
    ],
)
def test_sentence_says_if_the_answer_is_right_and_why(
    answer: Passage | None, labels: list[Passage], outcome: Outcome, sentence: str
) -> None:
    assert judge(answer, labels) is outcome
    assert verdict(answer, labels, outcome) == sentence
