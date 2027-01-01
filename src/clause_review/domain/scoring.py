"""Decides whether a model's answer is right, by comparing it with the expert labels.

The rule and its limits are recorded in `docs/decisions/0001-scoring-rule.md`.
"""

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import Enum
from typing import NamedTuple

from clause_review.domain.answers import Answer, Passage

MIN_OVERLAP = 0.5

_MAX_PROBLEMS_SHOWN = 5

_CLEANING = str.maketrans({".": None, ",": None, ";": None, ":": None, "/": " "})


class Question(NamedTuple):
    """One clause type in one contract. The model answers each question once."""

    contract_id: str
    clause_type: str


def question_of(answer: Answer) -> Question:
    """Return the question that an answer belongs to."""
    return Question(answer.contract_id, answer.clause_type)


class Outcome(Enum):
    """The ways an answer can be right or wrong."""

    RIGHT_PASSAGE = "right passage"
    RIGHT_NO_CLAUSE = "right no clause"
    WRONG_PASSAGE = "wrong passage"
    MISSED_CLAUSE = "missed clause"
    FALSE_FIND = "false find"

    @property
    def is_right(self) -> bool:
        """Whether the answer counts as right."""
        return self in (Outcome.RIGHT_PASSAGE, Outcome.RIGHT_NO_CLAUSE)


class AnswerCountError(ValueError):
    """There is not exactly one answer for each contract and clause type."""


@dataclass(frozen=True, slots=True)
class Tally:
    """How often each outcome occurred in a group of answers."""

    counts: Counter[Outcome]

    @property
    def answers(self) -> int:
        """The number of answers the error rate rests on."""
        return self.counts.total()

    @property
    def errors(self) -> int:
        """The number of wrong answers."""
        return sum(count for outcome, count in self.counts.items() if not outcome.is_right)

    @property
    def error_rate(self) -> float:
        """The share of wrong answers. Without any answers it is a `ZeroDivisionError`."""
        return self.errors / self.answers

    @property
    def error_rate_of_no_clause(self) -> float:
        """The error rate of a model that always says "no clause found".

        It is wrong wherever the experts marked a passage, so it looks good for a rare clause type.
        """
        marked = (Outcome.RIGHT_PASSAGE, Outcome.WRONG_PASSAGE, Outcome.MISSED_CLAUSE)
        return sum(self.counts[outcome] for outcome in marked) / self.answers


def word_overlap(first: str, second: str) -> float:
    """Return the shared words of two texts as a share of all their words (Jaccard).

    The rule is the one of `get_jaccard` in `evaluate.py` by the authors of CUAD, see
    https://github.com/TheAtticusProject/cuad. It ignores case and the characters `.,;:`, and a
    slash separates words like a space.
    """
    first_words, second_words = _words(first), _words(second)
    return len(first_words & second_words) / len(first_words | second_words)


def judge(answer: Passage | None, labels: Sequence[Passage]) -> Outcome:
    """Compare one answer with all passages the experts marked for the same question.

    `None` is the answer "no clause found". No labels means that the experts marked nothing. One
    label with enough overlap is enough. The positions of the passages play no role.
    """
    if answer is None:
        return Outcome.MISSED_CLAUSE if labels else Outcome.RIGHT_NO_CLAUSE
    if not labels:
        return Outcome.FALSE_FIND
    if any(word_overlap(answer.text, label.text) >= MIN_OVERLAP for label in labels):
        return Outcome.RIGHT_PASSAGE
    return Outcome.WRONG_PASSAGE


def passages_by_question(
    labels: Iterable[tuple[Question, Passage]],
) -> defaultdict[Question, list[Passage]]:
    """Collect what the experts marked for each question. Any other question has no passages."""
    passages: defaultdict[Question, list[Passage]] = defaultdict(list)
    for question, passage in labels:
        passages[question].append(passage)
    return passages


def judge_all(
    answers: Iterable[tuple[Question, Passage | None]],
    labels: Iterable[tuple[Question, Passage]],
) -> dict[Question, Outcome]:
    """Judge the answer to every question, sorted by contract and clause type.

    The questions are all combinations of the contracts and clause types that occur in the answers
    or the labels. A contract that occurs in neither cannot be noticed here.

    Raises:
        AnswerCountError: If a question has no answer or several, or if there are no questions. An
            error rate over an incomplete set would look like a complete one.
    """
    answers_to: defaultdict[Question, list[Passage | None]] = defaultdict(list)
    for question, answer in answers:
        answers_to[question].append(answer)
    labels_for = passages_by_question(labels)

    questions = _all_questions(answers_to.keys() | labels_for.keys())
    _require_one_answer_each({question: len(answers_to[question]) for question in questions})
    return {
        question: judge(answers_to[question][0], labels_for[question]) for question in questions
    }


def tally(outcomes: Iterable[Outcome]) -> Tally:
    """Count the outcomes of a group of answers."""
    return Tally(Counter(outcomes))


def tally_by_clause_type(outcomes: Mapping[Question, Outcome]) -> dict[str, Tally]:
    """Count the outcomes for each clause type, sorted by name."""
    groups: defaultdict[str, list[Outcome]] = defaultdict(list)
    for question, outcome in outcomes.items():
        groups[question.clause_type].append(outcome)
    return {clause_type: tally(groups[clause_type]) for clause_type in sorted(groups)}


def _words(text: str) -> set[str]:
    # Only a space separates words, as in the original rule. `split()` without an argument would
    # also split at line breaks and drop the empty words that double spaces leave behind, and so
    # give other results. It also keeps the set from being empty, so the division is always safe.
    return set(text.translate(_CLEANING).lower().split(" "))


def _all_questions(seen: Iterable[Question]) -> list[Question]:
    seen = set(seen)
    contract_ids = sorted({question.contract_id for question in seen})
    clause_types = sorted({question.clause_type for question in seen})
    return [
        Question(contract_id, clause_type)
        for contract_id in contract_ids
        for clause_type in clause_types
    ]


def _require_one_answer_each(answer_counts: Mapping[Question, int]) -> None:
    if not answer_counts:
        raise AnswerCountError("There are no answers and no labels.")
    problems = [
        f"{question.contract_id} / {question.clause_type}: {count} answers"
        for question, count in answer_counts.items()
        if count != 1
    ]
    if not problems:
        return
    shown = problems[:_MAX_PROBLEMS_SHOWN]
    if len(problems) > len(shown):
        shown.append(f"and {len(problems) - len(shown)} more")
    raise AnswerCountError(
        "Each contract and clause type needs exactly one answer. Found:\n  " + "\n  ".join(shown)
    )
