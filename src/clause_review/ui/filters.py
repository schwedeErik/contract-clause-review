"""The filters of the answer list, and the links that set them."""

from collections.abc import Collection
from dataclasses import dataclass
from enum import StrEnum
from typing import Any
from urllib.parse import parse_qs, urlencode

from clause_review.domain.answers import Answer
from clause_review.domain.triage import UNCERTAIN_BELOW, is_uncertain
from clause_review.ui.wording import NOT_FOUND

REVIEW_PATH = "/review"


class Result(StrEnum):
    """A kind of answer that the list can be narrowed to. The value is used in links."""

    NOT_FOUND = "not-found"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True, slots=True)
class Filters:
    """What the list is narrowed to. `None` means that there is no filter of this kind."""

    clause_type: str | None = None
    contract_id: str | None = None
    result: Result | None = None

    def accept(self, answer: Answer) -> bool:
        """Return whether the list shows this answer."""
        return (
            self.clause_type in (None, answer.clause_type)
            and self.contract_id in (None, answer.contract_id)
            and (self.result is not Result.NOT_FOUND or answer.passage is None)
            and (self.result is not Result.UNCERTAIN or is_uncertain(answer))
        )

    def grid_model(self) -> dict[str, Any]:
        """Return the same filters in the form that AG Grid needs."""
        wanted = {
            "clause_type": self.clause_type,
            "contract_id": self.contract_id,
            "answer": NOT_FOUND if self.result is Result.NOT_FOUND else None,
        }
        model: dict[str, Any] = {
            column: {"filterType": "text", "type": "equals", "filter": value}
            for column, value in wanted.items()
            if value is not None
        }
        if self.result is Result.UNCERTAIN:
            model["confidence"] = {
                "filterType": "number",
                "type": "lessThan",
                "filter": UNCERTAIN_BELOW,
            }
        return model


def review_link(filters: Filters) -> str:
    """Return the address of the review page with these filters."""
    values = {
        "result": filters.result,
        "clause": filters.clause_type,
        "contract": filters.contract_id,
    }
    return f"{REVIEW_PATH}?{urlencode({name: value for name, value in values.items() if value})}"


def read_link(
    search: str | None, clause_types: Collection[str], contract_ids: Collection[str]
) -> Filters | None:
    """Return the filters in the query of an address, `None` if there are none.

    Anyone can write an address, so unknown names and values are left out.
    """
    query = parse_qs((search or "").removeprefix("?"))
    clause_type = query.get("clause", [""])[0]
    contract_id = query.get("contract", [""])[0]
    result = query.get("result", [""])[0]
    filters = Filters(
        clause_type=clause_type if clause_type in clause_types else None,
        contract_id=contract_id if contract_id in contract_ids else None,
        result=Result(result) if result in {kind.value for kind in Result} else None,
    )
    return None if filters == Filters() else filters
