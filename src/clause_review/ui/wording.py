"""The words for a result and its confidence, the same in the charts, the list and the contract."""

FOUND = "Clause found"
NOT_FOUND = "No clause found"
UNCERTAIN = "Uncertain"
RIGHT = "Right"
FALSE_FIND = "Wrong: clause not there"
WRONG_PASSAGE = "Wrong: other passage"
MISSED_CLAUSE = "Wrong: clause missed"


def group_text(lowest: float, highest: float) -> str:
    """Return the name of a group of confidences."""
    return f"{lowest:.0%} or more" if highest == 1 else f"{lowest:.0%} to {highest:.0%}"


def confidence_text(confidence: float) -> str:
    """Return the confidence as a percentage, but never "100%", which would read as certain."""
    rounded = f"{confidence:.0%}"
    return ">99%" if rounded == "100%" else rounded
