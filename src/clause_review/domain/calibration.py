"""Compares the confidence of answers with the share of them that is right."""

from bisect import bisect_right
from collections.abc import Iterable
from dataclasses import dataclass
from math import sqrt

# Ten equal steps, except that the last one is split: most answers have a confidence above 99%, and
# the page shows them as one value.
_LOWEST = (0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.99)

# A common rule of thumb. Below it, a single answer moves the share by more than three points.
SMALL_GROUP = 30

_STANDARD_ERRORS_FOR_95_PERCENT = 1.96


@dataclass(frozen=True, slots=True)
class ConfidenceGroup:
    """Answers with a similar confidence. `lowest` belongs to the group, `highest` does not."""

    lowest: float
    highest: float
    answers: int
    right: int

    @property
    def share_right(self) -> float:
        """The share of right answers."""
        return self.right / self.answers

    @property
    def interval(self) -> tuple[float, float]:
        """Where the share may plausibly lie: the 95% interval by Wilson.

        It treats the answers as independent. Answers about the same contract are not quite, so the
        real uncertainty is a little larger.
        """
        z = _STANDARD_ERRORS_FOR_95_PERCENT
        share, n = self.share_right, self.answers
        middle = share + z**2 / (2 * n)
        spread = z * sqrt(share * (1 - share) / n + z**2 / (4 * n**2))
        scale = 1 + z**2 / n
        return max(0.0, (middle - spread) / scale), min(1.0, (middle + spread) / scale)

    @property
    def is_small(self) -> bool:
        """Whether the group has too few answers to say much."""
        return self.answers < SMALL_GROUP


def group_by_confidence(answers: Iterable[tuple[float, bool]]) -> list[ConfidenceGroup]:
    """Group answers, given as confidence and whether they are right, the lowest group first.

    Groups without answers are left out. A confidence of 1 belongs to the last group.

    Raises:
        ValueError: If a confidence is not between 0 and 1.
    """
    members: dict[int, list[bool]] = {}
    for confidence, is_right in answers:
        if not 0 <= confidence <= 1:
            raise ValueError(f"A confidence is between 0 and 1, not {confidence}.")
        members.setdefault(bisect_right(_LOWEST, confidence) - 1, []).append(is_right)
    limits = (*_LOWEST, 1.0)
    return [
        ConfidenceGroup(limits[index], limits[index + 1], len(group), sum(group))
        for index, group in sorted(members.items())
    ]
