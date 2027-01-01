"""The filters of the answer list, and the links that set them."""

from collections.abc import Collection
from dataclasses import dataclass
from enum import StrEnum
from typing import Any
from urllib.parse import parse_qs, urlencode

from clause_review.domain.answers import Answer
from clause_review.domain.scoring import Outcome
from clause_review.domain.triage import UNCERTAIN_BELOW, is_uncertain
from clause_review.ui.wording import NOT_FOUND

REVIEW_PATH = "/review"


class Result(StrEnum):
    """A kind of answer that the list can be narrowed to. The value is used in links."""

    NOT_FOUND = "not-found"
    UNCERTAIN = "uncertain"
    # These four compare the answer with the experts, and each answer is one of them.
    RIGHT = "right"
    FALSE_FIND = "false-find"
    WRONG_PASSAGE = "wrong-passage"
    MISSED_CLAUSE = "missed-clause"

    @property
    def needs_experts(self) -> bool:
        """Whether only the comparison with the experts shows that an answer is of this kind."""
        return self not in (Result.NOT_FOUND, Result.UNCERTAIN)


_RESULTS = {
    Outcome.RIGHT_PASSAGE: Result.RIGHT,
    Outcome.RIGHT_NO_CLAUSE: Result.RIGHT,
    Outcome.FALSE_FIND: Result.FALSE_FIND,
    Outcome.WRONG_PASSAGE: Result.WRONG_PASSAGE,
    Outcome.MISSED_CLAUSE: Result.MISSED_CLAUSE,
}


def compared_result(outcome: Outcome) -> Result:
    """Return the kind under which the list shows an answer with this outcome."""
    return _RESULTS[outcome]


@dataclass(frozen=True, slots=True)
class Filters:
    """What the list is narrowed to. `None` means that there is no filter of this kind."""

    clause_type: str | None = None
    contract_id: str | None = None
    result: Result | None = None
    up_to: float | None = None
    """The highest confidence. It comes from the review planner and has no field of its own."""

    def accept(self, answer: Answer, outcome: Outcome) -> bool:
        """Return whether the list shows this answer, which has this outcome."""
        return (
            self.clause_type in (None, answer.clause_type)
            and self.contract_id in (None, answer.contract_id)
            and (self.result is not Result.NOT_FOUND or answer.passage is None)
            and (self.result is not Result.UNCERTAIN or is_uncertain(answer))
            and self._compared_result() in (None, compared_result(outcome))
            and (self.up_to is None or answer.confidence <= self.up_to)
        )

    def grid_model(self) -> dict[str, Any]:
        """Return the same filters in the form that AG Grid needs."""
        wanted = {
            "clause_type": self.clause_type,
            "contract_id": self.contract_id,
            "answer": NOT_FOUND if self.result is Result.NOT_FOUND else None,
            "compared": self._compared_result(),
        }
        model: dict[str, Any] = {
            column: {"filterType": "text", "type": "equals", "filter": value}
            for column, value in wanted.items()
            if value is not None
        }
        limits = []
        if self.result is Result.UNCERTAIN:
            limits.append(_limit("lessThan", UNCERTAIN_BELOW))
        if self.up_to is not None:
            limits.append(_limit("lessThanOrEqual", self.up_to))
        if len(limits) == 1:
            model["confidence"] = limits[0]
        elif limits:
            model["confidence"] = {"filterType": "number", "operator": "AND", "conditions": limits}
        return model

    def _compared_result(self) -> Result | None:
        return self.result if self.result and self.result.needs_experts else None


def _limit(kind: str, confidence: float) -> dict[str, Any]:
    return {"filterType": "number", "type": kind, "filter": confidence}


def review_link(filters: Filters) -> str:
    """Return the address of the review page with these filters."""
    values = {
        "result": filters.result,
        "clause": filters.clause_type,
        "contract": filters.contract_id,
        "up-to": filters.up_to,
    }
    given = {name: value for name, value in values.items() if value is not None}
    return f"{REVIEW_PATH}?{urlencode(given)}"


def read_link(
    search: str | None, clause_types: Collection[str], contract_ids: Collection[str]
) -> Filters | None:
    """Return the filters in the query of an address, `None` if there are none.

    Anyone can write an address, so unknown names and values are left out. The review planner in
    `viewer/` writes such addresses too.
    """
    query = parse_qs((search or "").removeprefix("?"))
    clause_type = query.get("clause", [""])[0]
    contract_id = query.get("contract", [""])[0]
    result = query.get("result", [""])[0]
    filters = Filters(
        clause_type=clause_type if clause_type in clause_types else None,
        contract_id=contract_id if contract_id in contract_ids else None,
        result=Result(result) if result in {kind.value for kind in Result} else None,
        up_to=_confidence(query.get("up-to", [""])[0]),
    )
    return None if filters == Filters() else filters


def _confidence(text: str) -> float | None:
    try:
        confidence = float(text)
    except ValueError:
        return None
    # Not true for "nan", which is a number for Python.
    return confidence if 0 <= confidence <= 1 else None
