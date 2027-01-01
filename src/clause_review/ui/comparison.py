"""Says in words how an answer compares with what the experts marked."""

from collections.abc import Sequence

from clause_review.domain.answers import Passage
from clause_review.domain.scoring import Outcome


def verdict(answer: Passage | None, labels: Sequence[Passage], outcome: Outcome) -> str:
    """Return whether the answer is right, and why, in one sentence.

    `labels` are the passages that the experts marked for the same question, and `outcome` is what
    `judge` says about the answer and these labels.
    """
    several = len(labels) > 1
    match outcome:
        case Outcome.RIGHT_PASSAGE:
            if several:
                return f"Right: this is one of {len(labels)} passages that the experts marked."
            return "Right: the experts marked this clause too."
        case Outcome.RIGHT_NO_CLAUSE:
            return "Right: the model found nothing, and the experts marked nothing either."
        case Outcome.FALSE_FIND:
            return "Wrong: the experts marked no clause of this type."
        case Outcome.MISSED_CLAUSE:
            marked = f"{len(labels)} passages" if several else "a passage"
            return f"Wrong: the model found nothing, but the experts marked {marked}."
        case Outcome.WRONG_PASSAGE:
            if answer is not None and any(answer.overlaps(label) for label in labels):
                # Not "another passage", because the contract shows both marks on the same words.
                return (
                    "Wrong: it overlaps what the experts marked, but less than half of the words "
                    "are the same."
                )
            other = f"{len(labels)} other passages" if several else "another passage"
            return f"Wrong: the experts marked {other}."
