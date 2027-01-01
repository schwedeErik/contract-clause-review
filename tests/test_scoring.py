import pytest

from clause_review.domain.answers import Passage
from clause_review.domain.scoring import (
    AnswerCountError,
    Outcome,
    Question,
    judge,
    judge_all,
    tally,
    tally_by_clause_type,
    word_overlap,
)


def passage(text: str, start: int = 0) -> Passage:
    return Passage(text=text, start=start, end=start + len(text))


@pytest.mark.parametrize(
    ("first", "second", "overlap"),
    [
        ("laws of Ireland", "laws of Ireland", 1),
        ("laws of Ireland", "ends in May", 0),
        ("one two three", "one two four", 2 / 4),
        ("one two three four", "one two five", 2 / 5),
        ("one two three", "one two", 2 / 3),
    ],
)
def test_word_overlap_is_shared_words_by_all_words(first: str, second: str, overlap: float) -> None:
    assert word_overlap(first, second) == overlap
    assert word_overlap(second, first) == overlap


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("LAWS of Ireland", "laws of ireland"),
        ("Term: one year; renewed, once.", "term one year renewed once"),
        ("and/or", "and or"),
        ("U.S.", "us"),
    ],
)
def test_word_overlap_ignores_case_and_some_punctuation(first: str, second: str) -> None:
    assert word_overlap(first, second) == 1


@pytest.mark.parametrize(
    ("first", "second", "overlap"),
    [
        # Other punctuation belongs to the word.
        ("(Ireland)", "Ireland", 0),
        # A line break does not separate words: "of\nIreland" is one word.
        ("laws of\nIreland", "laws of Ireland", 1 / 4),
        # A double space leaves an empty word behind.
        ("laws  of", "laws of", 2 / 3),
    ],
)
def test_word_overlap_keeps_the_quirks_of_the_original_rule(
    first: str, second: str, overlap: float
) -> None:
    assert word_overlap(first, second) == overlap


def test_text_that_is_only_punctuation_matches_no_words() -> None:
    assert word_overlap(".,;:", "laws of Ireland") == 0
    assert word_overlap(".", ";") == 1


@pytest.mark.parametrize(
    ("answer", "label", "outcome"),
    [
        ("laws of Ireland", "laws of Ireland", Outcome.RIGHT_PASSAGE),
        # 3 of 5 words
        ("the laws of Ireland", "laws of Ireland apply", Outcome.RIGHT_PASSAGE),
        # 2 of 4 words, exactly 0.5
        ("one two three", "one two four", Outcome.RIGHT_PASSAGE),
        # 2 of 5 words
        ("one two three four", "one two five", Outcome.WRONG_PASSAGE),
        ("ends in May", "laws of Ireland", Outcome.WRONG_PASSAGE),
        (".,;:", "laws of Ireland", Outcome.WRONG_PASSAGE),
    ],
)
def test_a_passage_is_right_from_half_of_the_words(
    answer: str, label: str, outcome: Outcome
) -> None:
    assert judge(passage(answer), [passage(label)]) is outcome


def test_no_clause_found_is_right_only_if_the_experts_marked_nothing() -> None:
    assert judge(None, []) is Outcome.RIGHT_NO_CLAUSE
    assert judge(None, [passage("laws of Ireland")]) is Outcome.MISSED_CLAUSE


@pytest.mark.parametrize("text", ["laws of Ireland", "."])
def test_a_passage_is_a_false_find_if_the_experts_marked_nothing(text: str) -> None:
    assert judge(passage(text), []) is Outcome.FALSE_FIND


def test_one_of_several_labels_is_enough() -> None:
    labels = [passage("ends in May"), passage("laws of Ireland"), passage("two years")]

    assert judge(passage("laws of Ireland"), labels) is Outcome.RIGHT_PASSAGE
    assert judge(passage("courts of Ireland only"), labels) is Outcome.WRONG_PASSAGE


def test_several_labels_are_not_added_up() -> None:
    labels = [passage("one two"), passage("three four")]

    # Two of six words with each label, although the answer contains both.
    answer = passage("one two three four five six")

    assert judge(answer, labels) is Outcome.WRONG_PASSAGE


def test_limits_of_the_rule_that_the_decision_record_names() -> None:
    label = passage("the supplier may not assign this agreement")

    without_not = passage("the supplier may assign this agreement")
    most_of_the_label = passage("the supplier may not")
    other_order = passage("this agreement may not assign the supplier")
    other_place = passage(label.text, start=5000)
    label_in_longer_answer = passage(
        f"{label.text} without prior written consent of the buyer and every lender"
    )

    assert judge(without_not, [label]) is Outcome.RIGHT_PASSAGE
    assert judge(most_of_the_label, [label]) is Outcome.RIGHT_PASSAGE
    assert judge(other_order, [label]) is Outcome.RIGHT_PASSAGE
    assert judge(other_place, [label]) is Outcome.RIGHT_PASSAGE
    assert judge(label_in_longer_answer, [label]) is Outcome.WRONG_PASSAGE


def test_only_two_outcomes_are_right() -> None:
    right = {outcome for outcome in Outcome if outcome.is_right}

    assert right == {Outcome.RIGHT_PASSAGE, Outcome.RIGHT_NO_CLAUSE}


def test_judge_all_compares_each_answer_with_the_labels_of_its_own_question() -> None:
    law, term = passage("laws of Ireland"), passage("ends in May")
    answers = [
        (Question("b", "Term"), term),
        (Question("b", "Law"), None),
        (Question("a", "Term"), law),
        (Question("a", "Law"), law),
    ]
    labels = [
        (Question("a", "Law"), term),
        (Question("a", "Law"), law),
        (Question("a", "Term"), term),
        (Question("b", "Law"), law),
    ]

    assert list(judge_all(answers, labels).items()) == [
        (("a", "Law"), Outcome.RIGHT_PASSAGE),
        (("a", "Term"), Outcome.WRONG_PASSAGE),
        (("b", "Law"), Outcome.MISSED_CLAUSE),
        (("b", "Term"), Outcome.FALSE_FIND),
    ]


def test_a_second_answer_to_the_same_question_is_an_error() -> None:
    question = Question("a", "Law")

    with pytest.raises(AnswerCountError, match="a / Law: 2 answers"):
        judge_all([(question, None), (question, None)], [])


def test_a_label_without_an_answer_is_an_error() -> None:
    answers = [(Question("a", "Law"), None)]
    labels = [(Question("b", "Law"), passage("laws of Ireland"))]

    with pytest.raises(AnswerCountError, match="b / Law: 0 answers"):
        judge_all(answers, labels)


def test_a_missing_answer_is_an_error_even_if_the_experts_marked_nothing() -> None:
    answers = [
        (Question("a", "Law"), None),
        (Question("a", "Term"), None),
        (Question("b", "Law"), None),
    ]

    with pytest.raises(AnswerCountError, match="b / Term: 0 answers"):
        judge_all(answers, [])


def test_nothing_to_judge_is_an_error() -> None:
    with pytest.raises(AnswerCountError, match="no answers"):
        judge_all([], [])


def test_a_long_list_of_missing_answers_is_shortened() -> None:
    labels = [(Question(f"contract {number}", "Law"), passage("law")) for number in range(7)]

    with pytest.raises(AnswerCountError, match=r"contract 4 / Law: 0 answers\n  and 2 more$"):
        judge_all([], labels)


def test_tally_keeps_the_outcomes_apart() -> None:
    counted = tally([*Outcome, Outcome.MISSED_CLAUSE, Outcome.RIGHT_PASSAGE, Outcome.FALSE_FIND])

    assert counted.counts == {
        Outcome.RIGHT_PASSAGE: 2,
        Outcome.RIGHT_NO_CLAUSE: 1,
        Outcome.WRONG_PASSAGE: 1,
        Outcome.MISSED_CLAUSE: 2,
        Outcome.FALSE_FIND: 2,
    }
    assert (counted.errors, counted.answers, counted.error_rate) == (5, 8, 5 / 8)


def test_error_rates_are_counted_per_clause_type() -> None:
    by_clause_type = tally_by_clause_type(
        {
            Question("a", "Term"): Outcome.RIGHT_PASSAGE,
            Question("b", "Term"): Outcome.RIGHT_NO_CLAUSE,
            Question("a", "Law"): Outcome.MISSED_CLAUSE,
            Question("b", "Law"): Outcome.RIGHT_PASSAGE,
        }
    )

    assert list(by_clause_type) == ["Law", "Term"]
    assert (by_clause_type["Law"].error_rate, by_clause_type["Law"].answers) == (0.5, 2)
    assert (by_clause_type["Term"].error_rate, by_clause_type["Term"].answers) == (0, 2)


def test_always_saying_no_clause_is_wrong_wherever_experts_marked_something() -> None:
    marked = [Outcome.RIGHT_PASSAGE, Outcome.WRONG_PASSAGE, Outcome.MISSED_CLAUSE]
    unmarked = [Outcome.RIGHT_NO_CLAUSE, Outcome.FALSE_FIND]

    assert tally(marked + unmarked).error_rate_of_no_clause == 3 / 5
    assert tally(unmarked).error_rate_of_no_clause == 0
