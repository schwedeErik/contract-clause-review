"""What legal experts marked in the contracts, for the clause types this project covers."""

from collections.abc import Iterable
from dataclasses import dataclass

from clause_review.domain.answers import Passage

# Spelled as in the question ids of CUAD.
CLAUSE_TYPES: tuple[str, ...] = (
    "Expiration Date",
    "Renewal Term",
    "Notice Period To Terminate Renewal",
    "Governing Law",
    "Termination For Convenience",
    "Anti-Assignment",
    "Change Of Control",
    "Cap On Liability",
)


@dataclass(frozen=True, slots=True)
class Label:
    """One passage that experts marked for a clause type."""

    contract_id: str
    clause_type: str
    passage: Passage


@dataclass(frozen=True, slots=True)
class LabelCount:
    """How much the experts marked for one clause type."""

    clause_type: str
    contracts: int
    labels: int


def count_labels(labels: Iterable[Label]) -> list[LabelCount]:
    """Count labels, and contracts with at least one label, for every covered clause type."""
    contract_ids: dict[str, list[str]] = {clause_type: [] for clause_type in CLAUSE_TYPES}
    for label in labels:
        contract_ids[label.clause_type].append(label.contract_id)
    return [
        LabelCount(clause_type, contracts=len(set(ids)), labels=len(ids))
        for clause_type, ids in contract_ids.items()
    ]
