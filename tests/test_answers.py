import pytest

from clause_review.domain.answers import Answer, Passage


@pytest.mark.parametrize(("text", "start", "end"), [("", 3, 3), ("May", -1, 2), ("May", 0, 4)])
def test_passage_refuses_impossible_positions(text: str, start: int, end: int) -> None:
    with pytest.raises(ValueError, match=r"needs text|does not fit"):
        Passage(text=text, start=start, end=end)


@pytest.mark.parametrize("confidence", [-0.01, 1.01, float("nan")])
def test_answer_refuses_a_confidence_that_is_not_a_share(confidence: float) -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        Answer("a", "c", "Title", "Governing Law", confidence, None)
