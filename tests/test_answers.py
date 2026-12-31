import pytest

from clause_review.domain.answers import Answer, MarkedText, Passage, mark_passage

TEXT = "Term: ends on 1 May. Law: Ireland."


def test_mark_passage_cuts_the_text_around_the_passage() -> None:
    marked = mark_passage(TEXT, Passage(text="1 May", start=14, end=19))

    assert marked == MarkedText(before="Term: ends on ", marked="1 May", after=". Law: Ireland.")


@pytest.mark.parametrize(
    ("passage", "before", "after"),
    [
        (Passage(text="Term", start=0, end=4), "", TEXT[4:]),
        (Passage(text="Ireland.", start=26, end=34), TEXT[:26], ""),
    ],
)
def test_mark_passage_at_the_edges(passage: Passage, before: str, after: str) -> None:
    assert mark_passage(TEXT, passage) == MarkedText(before, passage.text, after)


@pytest.mark.parametrize("start", [15, 1000])
def test_mark_passage_refuses_a_position_with_other_text(start: int) -> None:
    with pytest.raises(ValueError, match="is not the passage's text"):
        mark_passage(TEXT, Passage(text="1 May", start=start, end=start + 5))


@pytest.mark.parametrize(("text", "start", "end"), [("", 3, 3), ("May", -1, 2), ("May", 0, 4)])
def test_passage_refuses_impossible_positions(text: str, start: int, end: int) -> None:
    with pytest.raises(ValueError, match=r"needs text|does not fit"):
        Passage(text=text, start=start, end=end)


@pytest.mark.parametrize("confidence", [-0.01, 1.01, float("nan")])
def test_answer_refuses_a_confidence_that_is_not_a_share(confidence: float) -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        Answer("a", "c", "Title", "Governing Law", confidence, None)
