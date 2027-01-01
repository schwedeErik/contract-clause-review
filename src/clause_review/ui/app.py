"""Builds the Dash app and connects the page to the data."""

import re
from dataclasses import replace
from pathlib import Path
from typing import Any

from dash import ClientsideFunction, Dash, Input, Output, State, ctx, no_update
from dash.exceptions import PreventUpdate

from clause_review.data.contract_names import contract_names
from clause_review.data.repository import PageRepository, RepositoryError, Source
from clause_review.domain.scoring import judge_all, passages_by_question, question_of
from clause_review.ui.answer_list import (
    ANSWER_COUNT_ID,
    ANSWER_LIST_ID,
    CLAUSE_TYPE_FILTER_ID,
    CLEAR_FILTERS_ID,
    CONTRACT_FILTER_ID,
    RESULT_FILTER_ID,
    UP_TO_ID,
    AnswerRow,
    answer_row,
    count_text,
)
from clause_review.ui.comparison import verdict
from clause_review.ui.filters import Filters, Result, read_link
from clause_review.ui.layout import (
    ADDRESS_ID,
    DECISION_BAR_ID,
    NO_SELECTION_DETAIL,
    NO_SELECTION_HEADING,
    OVERVIEW_ID,
    PASSAGE_DETAIL_ID,
    PASSAGE_HEADING_ID,
    REVIEW_ID,
    SHOWN_CONTRACT_ID,
    VIEWER_ID,
    page,
)
from clause_review.ui.mode import MODE_SCRIPT, follow_mode
from clause_review.ui.overview import CHART_IDS, CHARTS_WITH_LINKS, PLANNER_ID
from clause_review.ui.source_line import keep_source_line_right
from clause_review.ui.wording import confidence_text
from contract_viewer import ContractViewer

HEALTH_PATH = "/health"


def create_app(repository: PageRepository) -> Dash:
    """Create the app for one source of contracts and answers.

    Raises:
        RepositoryError: If the answers or the expert labels cannot be read.
        AnswerCountError: If a contract and clause type has no answer or several.
    """
    app = Dash(
        __name__,
        title="Contract clause review",
        update_title="",
        assets_folder=str(Path(__file__).parent / "assets"),
        assets_ignore=re.escape(MODE_SCRIPT),
    )
    # Screen readers choose the pronunciation by it, and Dash leaves it out.
    app.index_string = app.index_string.replace("<html>", '<html lang="en">')
    # Dash puts its scripts in a footer. For screen readers, the page would have two of them.
    app.index_string = re.sub(r"<(/?)footer>", r"<\1div>", app.index_string)
    follow_mode(app, CHART_IDS)
    names = contract_names()
    answers = {
        answer.answer_id: replace(
            answer, contract_title=names.get(answer.contract_title, answer.contract_title)
        )
        for answer in repository.list_answers()
    }
    labels = repository.list_labels()
    outcomes = judge_all(
        ((question_of(answer), answer.passage) for answer in answers.values()), labels
    )
    marked_by_experts = passages_by_question(labels)
    app.layout = page(list(answers.values()), outcomes, repository.source())

    def health() -> str:
        # The host restarts the app when this fails, and a restart does not repair data.
        # So this only says that the server answers.
        return "ok"

    app.server.add_url_rule(HEALTH_PATH, view_func=health)

    if repository.source() is not Source.FILES:  # The files alone never change the line.
        keep_source_line_right(app, repository, Input(SHOWN_CONTRACT_ID, "data"))

    clause_types = {answer.clause_type for answer in answers.values()}
    contract_ids = {answer.contract_id for answer in answers.values()}

    app.clientside_callback(  # type: ignore[no-untyped-call]  # Dash ships it without types.
        ClientsideFunction("pages", "show"),
        Output(OVERVIEW_ID, "hidden"),
        Output(REVIEW_ID, "hidden"),
        Input(ADDRESS_ID, "pathname"),
    )
    links = [*((chart_id, "clickData") for chart_id in CHARTS_WITH_LINKS), (PLANNER_ID, "opened")]
    app.clientside_callback(  # type: ignore[no-untyped-call]  # Dash ships it without types.
        ClientsideFunction("pages", "follow"),
        Output(ADDRESS_ID, "href"),
        *(Output(*link) for link in links),
        *(Input(*link) for link in links),
        prevent_initial_call=True,
    )

    @app.callback(
        Output(CLAUSE_TYPE_FILTER_ID, "value"),
        Output(CONTRACT_FILTER_ID, "value"),
        Output(RESULT_FILTER_ID, "value"),
        Output(UP_TO_ID, "data"),
        Input(ADDRESS_ID, "search"),
        Input(CLEAR_FILTERS_ID, "n_clicks"),
    )
    def set_filters(
        search: str | None, _clicks: int | None
    ) -> tuple[str | None, str | None, Result | None, float | None]:
        cleared = ctx.triggered_id == CLEAR_FILTERS_ID
        filters = Filters() if cleared else read_link(search, clause_types, contract_ids)
        if filters is None:
            # An address without filters leaves those that the visitor has chosen.
            raise PreventUpdate
        return filters.clause_type, filters.contract_id, filters.result, filters.up_to

    @app.callback(
        Output(ANSWER_LIST_ID, "filterModel"),
        Output(ANSWER_COUNT_ID, "children"),
        Output(ANSWER_LIST_ID, "selectedRows"),
        Output(VIEWER_ID, "compare"),
        Input(CLAUSE_TYPE_FILTER_ID, "value"),
        Input(CONTRACT_FILTER_ID, "value"),
        Input(RESULT_FILTER_ID, "value"),
        Input(UP_TO_ID, "data"),
        prevent_initial_call=True,
    )
    def filter_answers(
        clause_type: str | None, contract_id: str | None, result: str | None, up_to: float | None
    ) -> tuple[dict[str, Any], str, Any, Any]:
        filters = Filters(clause_type, contract_id, Result(result) if result else None, up_to)
        shown = [
            answer
            for answer in answers.values()
            if filters.accept(answer, outcomes[question_of(answer)])
        ]
        # With a single answer, there is nothing to choose, so it opens by itself.
        selected = (
            [answer_row(shown[0], outcomes[question_of(shown[0])])]
            if len(shown) == 1
            else no_update
        )
        count = count_text(len(shown), len(answers), least_confident=up_to is not None)
        # This choice gives away what the experts marked, so there is nothing left to hide. Another
        # filter does not undo what the visitor has set with the switch.
        is_chosen = f"{RESULT_FILTER_ID}.value" in ctx.triggered_prop_ids
        compare = is_chosen and filters.result is not None and filters.result.needs_experts
        return filters.grid_model(), count, selected, compare or no_update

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
            "answer": Output(VIEWER_ID, "answerId"),
            "verdict": Output(VIEWER_ID, "verdict"),
            "experts": Output(VIEWER_ID, "experts"),
            "shown_contract": Output(SHOWN_CONTRACT_ID, "data"),
            "shown_answer": Output(DECISION_BAR_ID, "answerId"),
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
        answer = answers.get(selected_rows[0]["answer_id"])
        if answer is None:
            # The page is older than the app, which has other answers now.
            return _empty_panel(NO_SELECTION_HEADING, "This list is old. Load the page again.")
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
        question = question_of(answer)
        experts = marked_by_experts[question]
        return {
            "heading": answer.clause_type,
            "detail": f"{answer.contract_title}, confidence {confidence_text(answer.confidence)}",
            "text": text,
            "start": None if passage is None else passage.start,
            "end": None if passage is None else passage.end,
            "quote": None if passage is None else passage.text,
            "label": f"Text of {answer.contract_title}",
            "answer": answer.answer_id,
            "verdict": verdict(passage, experts, outcomes[question]),
            "experts": [
                ContractViewer.Experts(start=label.start, end=label.end, quote=label.text)
                for label in experts
            ],
            "shown_contract": answer.contract_id,
            "shown_answer": answer.answer_id,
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
        "answer": None,
        "verdict": None,
        "experts": [],
        "shown_contract": None,
        "shown_answer": None,
    }
