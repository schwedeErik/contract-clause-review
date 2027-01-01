"""Combines invented scores, without the model. Each word of a text is one token here."""

import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from clause_review.domain.candidates import Finding, Reading, choose_answer
from clause_review.domain.settings import Settings
from clause_review.domain.windows import Token, split_into_windows, split_words

SETTINGS = Settings()
ORIGINAL = json.loads(
    (Path(__file__).parent / "data" / "original_method.json").read_text(encoding="utf-8")
)
# The input starts with "no clause found", two tokens of the question and a separator.
OFFSET = 4
LOW = -20.0


def tokens_of(text: str) -> list[Token]:
    return [Token(0, word.start, word.stop) for word in split_words(text)]


def reading(
    window: range,
    no_clause: float,
    starts: Mapping[int, float] | None = None,
    ends: Mapping[int, float] | None = None,
) -> Reading:
    """Return scores that are low except for some tokens, named by their place in the contract."""

    def scores(high: Mapping[int, float]) -> list[float]:
        contract_part = [high.get(token, LOW) for token in window]
        return [no_clause / 2, LOW, LOW, LOW, *contract_part, LOW]

    return Reading(window, OFFSET, scores(starts or {}), scores(ends or {}))


def choose(text: str, *readings: Reading, settings: Settings = SETTINGS) -> Finding:
    return choose_answer(text, tokens_of(text), readings, settings)


def quote(finding: Finding) -> str | None:
    return finding.passage.text if finding.passage else None


def test_the_best_start_and_end_make_the_passage() -> None:
    text = "The law of Ireland applies."

    finding = choose(text, reading(range(5), -8, starts={1: 5}, ends={3: 5}))

    assert finding.passage is not None
    assert (finding.passage.text, finding.passage.start, finding.passage.end) == (
        "law of Ireland",
        4,
        18,
    )
    assert finding.confidence == pytest.approx(1, abs=1e-6)


def test_positions_are_right_behind_characters_outside_the_basic_plane() -> None:
    text = "🖋🖋 🖊🗎 signs\r\n\r\nin 🇮🇪 Ireland."

    finding = choose(text, reading(range(6), -8, starts={1: 5}, ends={4: 5}))

    assert finding.passage is not None
    assert finding.passage.text == "🖊🗎 signs\r\n\r\nin 🇮🇪"
    assert text[finding.passage.start : finding.passage.end] == finding.passage.text


def test_no_clause_found_has_a_confidence_of_its_own() -> None:
    finding = choose("a b", reading(range(2), 2, starts={0: 0.5}, ends={0: 0.5}))

    # Scores: 2 for "no clause found", 1 for "a", and three passages that are far behind.
    assert finding.passage is None
    assert finding.confidence == pytest.approx(math.exp(2) / (math.exp(2) + math.exp(1)))


def test_one_window_with_a_clause_is_enough() -> None:
    text = "a b c d e f"
    nothing = reading(range(0, 4), 12)
    clause = reading(range(2, 6), -6, starts={4: 3}, ends={5: 3})

    assert quote(choose(text, nothing, clause)) == "e f"


def test_a_passage_wins_a_tie() -> None:
    finding = choose("a b", reading(range(2), 6, starts={0: 3}, ends={0: 3}))

    assert quote(finding) == "a"
    assert finding.confidence == pytest.approx(0.5)


def test_an_answer_over_a_window_border_comes_whole_from_the_window_that_shows_it() -> None:
    text = "a b c d e f g h i j k l"
    windows = split_into_windows(12, size=8, stride=4)
    # The clause is "g h i j". The first window ends after "h", so it can only offer a part.
    cut = reading(windows[0], -6, starts={6: 9}, ends={7: 9})
    whole = reading(windows[1], -6, starts={6: 5}, ends={9: 5})

    assert quote(choose(text, cut, whole)) == "g h i j"


def test_the_end_may_lie_outside_the_part_with_the_most_context() -> None:
    text = "a b c d e f g h i j k l"
    windows = split_into_windows(12, size=8, stride=4)
    first = reading(windows[0], -6, starts={5: 5}, ends={7: 5})

    assert quote(choose(text, first, reading(windows[1], -6))) == "f g h"


def test_an_end_before_the_start_is_no_answer() -> None:
    finding = choose("a b c", reading(range(3), 0, starts={2: 5}, ends={0: 9, 2: -3}))

    assert quote(finding) == "c"


def test_scores_of_the_question_are_no_answer() -> None:
    plain = reading(range(2), 0, starts={0: 1}, ends={1: 1})
    start_scores = [*plain.start_scores]
    start_scores[1] = 50

    finding = choose("a b", Reading(range(2), OFFSET, start_scores, plain.end_scores))

    assert quote(finding) == "a b"


def test_a_contract_shorter_than_one_window_is_read_once() -> None:
    text = "Governed by Irish law."
    windows = split_into_windows(len(tokens_of(text)), size=444, stride=256)

    assert windows == [range(4)]
    assert quote(choose(text, reading(windows[0], -6, starts={2: 4}, ends={3: 4}))) == "Irish law."


def test_nearly_equal_passages_split_the_confidence() -> None:
    finding = choose("a b c", reading(range(3), -9, starts={0: 4}, ends={1: 4, 2: 4}))

    assert quote(finding) == "a b"
    assert finding.confidence == pytest.approx(0.5, abs=1e-3)


def test_the_same_words_at_two_places_are_one_candidate() -> None:
    text = "Irish  law or Irish\nlaw"
    scores = reading(range(5), -9, starts={0: 3, 3: 4}, ends={1: 3, 4: 4})
    narrow = Settings(max_answer_tokens=2)

    finding = choose(text, scores, settings=narrow)

    assert finding.passage is not None
    assert finding.passage.start == 14
    assert finding.confidence == pytest.approx(1, abs=1e-3)


def test_only_the_best_candidates_share_the_confidence() -> None:
    scores = reading(range(3), -9, starts={0: 4}, ends={0: 4, 1: 4, 2: 4})

    finding = choose("a b c", scores, settings=Settings(best_candidates=2))

    # "a" and "a b" are left. "No clause found" joins them, but its score is far lower.
    assert finding.confidence == pytest.approx(0.5, abs=1e-3)


def test_a_passage_longer_than_allowed_is_no_answer() -> None:
    scores = reading(range(3), -9, starts={0: 4}, ends={2: 4, 1: 1})

    assert quote(choose("a b c", scores, settings=Settings(max_answer_tokens=2))) == "a b"


def test_an_answer_consists_of_whole_words() -> None:
    text = "Under Irish-law."
    parts = [Token(0, 0, 5), Token(1, 6, 16), Token(2, 6, 16), Token(3, 6, 16)]
    scores = reading(range(4), -9, starts={1: 4, 2: 3}, ends={2: 4})

    finding = choose_answer(text, parts, [scores], SETTINGS)

    # Two candidates start at different tokens of the same word. They are one passage.
    assert quote(finding) == "Irish-law."
    assert finding.confidence == pytest.approx(1, abs=1e-3)


def test_without_any_passage_the_answer_is_no_clause() -> None:
    start_only_in_question = Reading(range(1), OFFSET, [0, 9, 9, 9, 1, LOW], [0, 9, 9, 9, 1, LOW])

    finding = choose("a", start_only_in_question, settings=Settings(best_candidates=3))

    assert finding == Finding(None, 1)


def test_without_a_reading_there_is_no_answer() -> None:
    with pytest.raises(ValueError, match="Without a reading"):
        choose("a")


@pytest.mark.parametrize("case", ORIGINAL["cases"], ids=lambda case: case["name"])
def test_answer_and_confidence_equal_those_of_the_original_code(case: dict[str, Any]) -> None:
    """Compare with results of the CUAD authors' `compute_predictions_logits`.

    The scores are invented, the texts are made up. The results come from the authors' `utils.py`
    at commit 67faa0e with Transformers 4.3.3. Cases in which the original cuts a word are not in
    the file, because this project returns whole words, see docs/decisions/0003.
    """
    text = case["text"]
    settings = Settings(**ORIGINAL["settings"])
    words = split_words(text)
    tokens = [Token(0, words[word].start, words[word].stop) for word in case["word_of_each_token"]]
    size = settings.max_input_tokens - case["offset"] - 1
    windows = split_into_windows(len(tokens), size, settings.stride)
    readings = [
        Reading(window, case["offset"], scores["start_scores"], scores["end_scores"])
        for window, scores in zip(windows, case["readings"], strict=True)
    ]

    finding = choose_answer(text, tokens, readings, settings)

    # The original joins words with one space, whatever stands between them in the contract.
    assert " ".join((quote(finding) or "").split()) == " ".join(case["answer"].split())
    assert finding.confidence == pytest.approx(case["confidence"], abs=1e-9)
