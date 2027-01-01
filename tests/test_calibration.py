from pathlib import Path

import pytest

from clause_review.data.parquet_repository import ParquetRepository
from clause_review.data.scoring_input import read_answers, read_labels
from clause_review.domain.calibration import ConfidenceGroup, group_by_confidence
from clause_review.domain.scoring import Question, judge_all, tally

DATA_FOLDER = Path(__file__).parent.parent / "data"


def test_answers_are_grouped_with_the_lower_limit_included() -> None:
    groups = group_by_confidence(
        [(0.1, True), (0.0999, False), (0.19, False), (0.9, True), (0.99, True), (1.0, False)]
    )

    assert groups == [
        ConfidenceGroup(0.0, 0.1, answers=1, right=0),
        ConfidenceGroup(0.1, 0.2, answers=2, right=1),
        ConfidenceGroup(0.9, 0.99, answers=1, right=1),
        ConfidenceGroup(0.99, 1.0, answers=2, right=1),
    ]
    assert groups[1].share_right == 0.5


def test_no_answers_give_no_groups() -> None:
    assert group_by_confidence([]) == []


@pytest.mark.parametrize("confidence", [-0.1, 1.1, float("nan")])
def test_an_impossible_confidence_is_refused(confidence: float) -> None:
    with pytest.raises(ValueError, match="between 0 and 1"):
        group_by_confidence([(confidence, True)])


@pytest.mark.parametrize(
    ("right", "answers", "low", "high"),
    [
        # Newcombe 1998, "Two-sided confidence intervals for the single proportion", table I.
        (81, 263, 0.2553, 0.3662),
        (15, 148, 0.0624, 0.1605),
        (0, 20, 0.0, 0.1611),
        (1, 29, 0.0061, 0.1718),
    ],
)
def test_interval_matches_published_values(
    right: int, answers: int, low: float, high: float
) -> None:
    interval = ConfidenceGroup(0, 1, answers, right).interval

    assert interval == pytest.approx((low, high), abs=0.0001)


@pytest.mark.parametrize(("answers", "is_small"), [(1, True), (29, True), (30, False)])
def test_groups_with_few_answers_are_marked(answers: int, is_small: bool) -> None:
    assert ConfidenceGroup(0, 1, answers, 1).is_small is is_small


def test_groups_of_the_committed_answers_add_up_to_the_result_of_the_scoring_command() -> None:
    outcomes = judge_all(
        read_answers(DATA_FOLDER / "answers.parquet"), read_labels(DATA_FOLDER / "labels.parquet")
    )
    total = tally(outcomes.values())

    groups = group_by_confidence(
        (answer.confidence, outcomes[Question(answer.contract_id, answer.clause_type)].is_right)
        for answer in ParquetRepository(DATA_FOLDER).list_answers()
    )

    assert sum(group.answers for group in groups) == total.answers == 816
    assert sum(group.right for group in groups) == total.answers - total.errors == 609
