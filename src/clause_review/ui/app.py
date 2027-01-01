"""Builds the Dash app and connects the page to the data."""

from pathlib import Path
from typing import Any

from dash import Dash, Input, Output, State, no_update

from clause_review.data.repository import PageRepository, RepositoryError, Source
from clause_review.ui.answer_list import (
    ANSWER_COUNT_ID,
    ANSWER_LIST_ID,
    CLAUSE_TYPE_FILTER_ID,
    CONTRACT_FILTER_ID,
    AnswerRow,
    count_text,
    filter_model,
)
from clause_review.ui.layout import (
    NO_SELECTION_DETAIL,
    NO_SELECTION_HEADING,
    PASSAGE_DETAIL_ID,
    PASSAGE_HEADING_ID,
    SHOWN_CONTRACT_ID,
    VIEWER_ID,
    page,
)
from clause_review.ui.source_line import keep_source_line_right
from clause_review.ui.wording import confidence_text

HEALTH_PATH = "/health"


def create_app(repository: PageRepository) -> Dash:
    """Create the app for one source of contracts and answers.

    Raises:
        RepositoryError: If the answers cannot be read.
    """
    app = Dash(
        __name__,
        title="Contract clause review",
        update_title="",
        assets_folder=str(Path(__file__).parent / "assets"),
    )
    answers = {answer.answer_id: answer for answer in repository.list_answers()}
    app.layout = page(list(answers.values()), repository.source())

    def health() -> str:
        # The host restarts the app when this fails, and a restart does not repair data.
        # So this only says that the server answers.
        return "ok"

    app.server.add_url_rule(HEALTH_PATH, view_func=health)

    if repository.source() is not Source.FILES:  # The files alone never change the line.
        keep_source_line_right(app, repository, Input(SHOWN_CONTRACT_ID, "data"))

    @app.callback(
        Output(ANSWER_LIST_ID, "filterModel"),
        Output(ANSWER_COUNT_ID, "children"),
        Input(CLAUSE_TYPE_FILTER_ID, "value"),
        Input(CONTRACT_FILTER_ID, "value"),
        prevent_initial_call=True,
    )
    def filter_answers(
        clause_type: str | None, contract_id: str | None
    ) -> tuple[dict[str, Any], str]:
        shown = sum(
            clause_type in (None, answer.clause_type) and contract_id in (None, answer.contract_id)
            for answer in answers.values()
        )
        return filter_model(clause_type, contract_id), count_text(shown, len(answers))

    # One callback for the whole panel. With several, a new position could meet the old text.
    @app.callback(
        output={
            "heading": Output(PASSAGE_HEADING_ID, "children"),
            "detail": Output(PASSAGE_DETAIL_ID, "children"),
            "text": Output(VIEWER_ID, "text"),
            "start": Output(VIEWER_ID, "start"),
            "end": Output(VIEWER_ID, "end"),
            "quote": Output(VIEWER_ID, "quote"),
            "label": Output(VIEWER_ID, "label"),
            "shown_contract": Output(SHOWN_CONTRACT_ID, "data"),
        },
        inputs={
            "selected_rows": Input(ANSWER_LIST_ID, "selectedRows"),
            "shown_contract": State(SHOWN_CONTRACT_ID, "data"),
        },
        prevent_initial_call=True,
    )
    def show_passage(
        selected_rows: list[AnswerRow] | None, shown_contract: str | None
    ) -> dict[str, Any]:
        if not selected_rows:
            return _empty_panel(NO_SELECTION_HEADING, NO_SELECTION_DETAIL)
        answer = answers[selected_rows[0]["answer_id"]]
        text: Any = no_update
        if answer.contract_id != shown_contract:
            try:
                text = repository.get_contract(answer.contract_id).text
            except RepositoryError:
                # Without this, the page would keep showing the contract of the last answer.
                app.logger.exception("Cannot load contract %s", answer.contract_id)
                return _empty_panel(
                    answer.clause_type,
                    f"{answer.contract_title} cannot be loaded at the moment. Select another "
                    "answer, or this one again later.",
                )
        passage = answer.passage
        return {
            "heading": answer.clause_type,
            "detail": f"{answer.contract_title}, confidence {confidence_text(answer.confidence)}",
            "text": text,
            "start": None if passage is None else passage.start,
            "end": None if passage is None else passage.end,
            "quote": None if passage is None else passage.text,
            "label": f"Text of {answer.contract_title}",
            "shown_contract": answer.contract_id,
        }

    return app


def _empty_panel(heading: str, detail: str) -> dict[str, Any]:
    return {
        "heading": heading,
        "detail": detail,
        "text": None,
        "start": None,
        "end": None,
        "quote": None,
        "label": None,
        "shown_contract": None,
    }
