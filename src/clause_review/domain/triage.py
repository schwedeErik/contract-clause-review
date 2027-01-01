"""Which answers deserve a closer look, and how many of them there are per clause type."""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from statistics import median

from clause_review.domain.answers import Answer

# The confidence is the answer's share among all candidates. Below one half, the others together
# weigh more than the answer. The limit follows from that and was not tuned on the results.
UNCERTAIN_BELOW = 0.5


@dataclass(frozen=True, slots=True)
class Counts:
    """How many answers found nothing and how many are uncertain. An answer can be both."""

    not_found: int = 0
    uncertain: int = 0


def is_uncertain(answer: Answer) -> bool:
    """Return whether the other candidates together weigh more than the answer."""
    return answer.confidence < UNCERTAIN_BELOW


def count_by_clause_type(answers: Iterable[Answer]) -> dict[str, Counts]:
    """Return the counts for each clause type that has an answer."""
    counts: dict[str, Counts] = {}
    for answer in answers:
        before = counts.get(answer.clause_type, Counts())
        counts[answer.clause_type] = Counts(
            not_found=before.not_found + (answer.passage is None),
            uncertain=before.uncertain + is_uncertain(answer),
        )
    return counts


def median_confidences(answers: Iterable[Answer]) -> dict[str, float | None]:
    """Return the median confidence of the passages of each clause type, the lowest one first.

    "No clause found" does not count, because its confidence and that of a passage do not compare
    well. Clause types without any passage have no median and come last.
    """
    confidences: defaultdict[str, list[float]] = defaultdict(list)
    for answer in answers:
        found = confidences[answer.clause_type]
        if answer.passage is not None:
            found.append(answer.confidence)
    medians = {name: median(found) if found else None for name, found in confidences.items()}
    return dict(sorted(medians.items(), key=lambda item: (item[1] is None, item[1] or 0, item[0])))
