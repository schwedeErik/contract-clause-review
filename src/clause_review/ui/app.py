"""Builds the Dash app and connects the page to the data."""

from pathlib import Path

from dash import Dash, Input, Output

from clause_review.data.sample import SampleRepository
from clause_review.domain.answers import mark_passage
from clause_review.ui.layout import (
    ANSWER_LIST_ID,
    PASSAGE_ID,
    AnswerRow,
    Children,
    page,
    passage_view,
)

HEALTH_PATH = "/health"


def create_app(repository: SampleRepository) -> Dash:
    """Create the app for one source of contracts and answers."""
    app = Dash(
        __name__,
        title="Contract clause review",
        update_title="",
        assets_folder=str(Path(__file__).parent / "assets"),
    )
    answers = {answer.answer_id: answer for answer in repository.list_answers()}
    app.layout = page(list(answers.values()))

    def health() -> str:
        # The host restarts the app when this fails, and a restart does not repair data.
        # So this only says that the server answers.
        return "ok"

    app.server.add_url_rule(HEALTH_PATH, view_func=health)

    @app.callback(Output(PASSAGE_ID, "children"), Input(ANSWER_LIST_ID, "selectedRows"))
    def show_passage(selected_rows: list[AnswerRow] | None) -> Children:
        if not selected_rows:
            return passage_view(None, None)
        answer = answers[selected_rows[0]["answer_id"]]
        if answer.passage is None:
            return passage_view(answer, None)
        contract = repository.get_contract(answer.contract_id)
        return passage_view(answer, mark_passage(contract.text, answer.passage))

    return app
