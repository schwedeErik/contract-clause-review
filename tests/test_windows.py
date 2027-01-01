import pytest

from clause_review.domain.windows import split_into_windows, split_words, window_with_most_context


def test_words_keep_their_position_behind_characters_outside_the_basic_plane() -> None:
    text = "🖋🖋 Müller\r\n\tsigns  🗎."

    words = split_words(text)

    assert [text[word.start : word.stop] for word in words] == ["🖋🖋", "Müller", "signs", "🗎."]


def test_a_no_break_space_is_part_of_a_word_but_a_narrow_one_is_not() -> None:
    assert split_words("§\u00a05 and\u202fso") == [range(0, 3), range(4, 7), range(8, 10)]


@pytest.mark.parametrize("text", ["", " \r\n\t", " \u00a0\u00a0 "])
def test_a_text_without_words_has_none(text: str) -> None:
    assert split_words(text) == []


@pytest.mark.parametrize(
    ("token_count", "windows"),
    [
        (0, []),
        (1, [range(0, 1)]),
        (8, [range(0, 8)]),
        (9, [range(0, 8), range(4, 9)]),
        (12, [range(0, 8), range(4, 12)]),
        (13, [range(0, 8), range(4, 12), range(8, 13)]),
    ],
)
def test_windows_overlap_and_the_last_one_ends_with_the_contract(
    token_count: int, windows: list[range]
) -> None:
    assert split_into_windows(token_count, size=8, stride=4) == windows


@pytest.mark.parametrize("token_count", [1, 443, 444, 445, 700, 701, 5000])
def test_no_token_is_left_out(token_count: int) -> None:
    windows = split_into_windows(token_count, size=444, stride=256)

    assert {token for window in windows for token in window} == set(range(token_count))


@pytest.mark.parametrize("stride", [0, -1, 9])
def test_a_stride_that_would_skip_tokens_is_refused(stride: int) -> None:
    with pytest.raises(ValueError, match="does not fit windows"):
        split_into_windows(20, size=8, stride=stride)


def test_each_token_belongs_to_the_window_that_shows_most_around_it() -> None:
    windows = [range(0, 8), range(4, 12)]

    owners = [window_with_most_context(token, windows) for token in range(12)]

    # Token 5 has two tokens to its right in the first window and one to its left in the second.
    assert owners == [0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 1]


def test_equal_context_goes_to_the_earlier_window() -> None:
    assert window_with_most_context(5, [range(0, 9), range(2, 11)]) == 0


def test_a_longer_window_wins_against_slightly_more_context() -> None:
    # Token 350 has 93 tokens beside it in the first window and 94 in the second.
    assert window_with_most_context(350, [range(0, 444), range(256, 450)]) == 0
    assert window_with_most_context(350, [range(0, 444), range(256, 700)]) == 1
