"""Turns the model's raw scores for all windows of a contract into one answer with one confidence.

The method is the one of the CUAD authors. `docs/decisions/0003-one-answer-per-question.md` records
it, its alternatives and what the confidence does not say.
"""

import heapq
import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import NamedTuple

from clause_review.domain.answers import Passage
from clause_review.domain.settings import Settings
from clause_review.domain.windows import Token, window_with_most_context


@dataclass(frozen=True, slots=True)
class Reading:
    """The model's raw scores for one window.

    There is one start and one end score for each token of the input. The first token stands for
    "no clause found", the question follows, and the window begins at `offset`.
    """

    window: range
    offset: int
    start_scores: Sequence[float]
    end_scores: Sequence[float]

    @property
    def no_clause_score(self) -> float:
        """How strongly the model sees no answer in this window."""
        return self.start_scores[0] + self.end_scores[0]


class Finding(NamedTuple):
    """The answer to one question. Without a passage, it is "no clause found"."""

    passage: Passage | None
    confidence: float


class _Candidate(NamedTuple):
    """A possible answer: some tokens of the contract, or none for "no clause found"."""

    score: float
    tokens: range | None


def choose_answer(
    text: str, tokens: Sequence[Token], readings: Sequence[Reading], settings: Settings
) -> Finding:
    """Choose between the best passages of all windows and "no clause found".

    The score of a passage is the score of its start plus the score of its end. "No clause found"
    has the lowest score it got in any window, because one window with a clause is enough. The
    highest score wins, and a passage wins a tie.

    The confidence is the winner's share when the scores of the best candidates are turned into
    shares of 1 (softmax). Nearly equal passages are separate candidates and split their share.

    Raises:
        ValueError: If there are no readings.
    """
    if not readings:
        raise ValueError("Without a reading there is nothing to choose from.")
    no_clause = _Candidate(min(reading.no_clause_score for reading in readings), None)
    # Sorting keeps the order of equal scores, so "no clause found" comes after an equal passage.
    ranked = sorted(
        [*_spans(readings, settings), no_clause],
        key=lambda candidate: candidate.score,
        reverse=True,
    )

    # The same words at two places are one finalist, at the place with the higher score.
    finalists: dict[str, tuple[float, Passage | None]] = {}
    for score, span in ranked:
        if len(finalists) == settings.best_candidates:
            break
        passage = None if span is None else _passage(text, tokens, span)
        finalists.setdefault(_wording(passage), (score, passage))
    finalists.setdefault(_wording(None), (no_clause.score, None))

    best_score, best_passage = next(iter(finalists.values()))
    shares = (math.exp(score - best_score) for score, _ in finalists.values())
    return Finding(best_passage, confidence=1 / math.fsum(shares))


def _spans(readings: Sequence[Reading], settings: Settings) -> Iterator[_Candidate]:
    """Yield every possible combination of the best starts and ends of each window."""
    windows = [reading.window for reading in readings]
    for index, reading in enumerate(readings):
        ends = _best_tokens(reading, reading.end_scores, settings.best_candidates)
        for start, start_score in _best_tokens(
            reading, reading.start_scores, settings.best_candidates
        ):
            # Windows overlap. Only the one that shows the most around a start may propose it.
            if window_with_most_context(start, windows) != index:
                continue
            for end, end_score in ends:
                if start <= end < start + settings.max_answer_tokens:
                    yield _Candidate(start_score + end_score, range(start, end + 1))


def _best_tokens(reading: Reading, scores: Sequence[float], count: int) -> list[tuple[int, float]]:
    """Return the contract tokens among the best input tokens, with their scores.

    The best are taken from the whole input, so the question and the special tokens can use up
    places. That is part of the original method.
    """
    best = heapq.nlargest(count, range(len(scores)), key=scores.__getitem__)
    contract_part = range(reading.offset, reading.offset + len(reading.window))
    return [
        (reading.window[index - reading.offset], scores[index])
        for index in best
        if index in contract_part
    ]


def _passage(text: str, tokens: Sequence[Token], span: range) -> Passage:
    start, end = tokens[span[0]].start, tokens[span[-1]].end
    return Passage(text[start:end], start, end)


def _wording(passage: Passage | None) -> str:
    """Return a text in which only the words count, not the spaces and line breaks."""
    return " ".join(passage.text.split()) if passage else ""
