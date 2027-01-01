"""The words for a result and its confidence, the same in the charts, the list and the contract."""

FOUND = "Clause found"
NOT_FOUND = "No clause found"
UNCERTAIN = "Uncertain"


def confidence_text(confidence: float) -> str:
    """Return the confidence as a percentage, but never "100%", which would read as certain."""
    rounded = f"{confidence:.0%}"
    return ">99%" if rounded == "100%" else rounded
