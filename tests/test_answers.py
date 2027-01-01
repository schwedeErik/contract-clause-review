import pytest

from clause_review.domain.answers import Answer, Passage, check_passage

TEXT = "Term: ends on 1 May. Law: Ireland."


@pytest.mark.parametrize(("text", "start"), [("Term", 0), ("1 May", 14), ("Ireland.", 26)])
def test_passage_at_its_position_is_accepted(text: str, start: int) -> None:
    check_passage(TEXT, Passage(text=text, start=start, end=start + len(text)))


@pytest.mark.parametrize("start", [15, 1000])
def test_position_with_other_text_is_refused(start: int) -> None:
    with pytest.raises(ValueError, match="is not the passage's text"):
        check_passage(TEXT, Passage(text="1 May", start=start, end=start + 5))


@pytest.mark.parametrize(("text", "start", "end"), [("", 3, 3), ("May", -1, 2), ("May", 0, 4)])
def test_passage_refuses_impossible_positions(text: str, start: int, end: int) -> None:
    with pytest.raises(ValueError, match=r"needs text|does not fit"):
        Passage(text=text, start=start, end=end)


@pytest.mark.parametrize(
    ("start", "end", "expected"),
    [(14, 19, True), (0, 15, True), (18, 20, True), (0, 30, True), (0, 14, False), (19, 30, False)],
)
def test_passages_overlap_if_they_share_a_character(start: int, end: int, expected: bool) -> None:
    passage = Passage(TEXT[14:19], 14, 19)
    other = Passage(TEXT[start:end], start, end)

    assert passage.overlaps(other) is expected
    assert other.overlaps(passage) is expected


@pytest.mark.parametrize("confidence", [-0.01, 1.01, float("nan")])
def test_answer_refuses_a_confidence_that_is_not_a_share(confidence: float) -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        Answer("a", "c", "Title", "Governing Law", confidence, None)
