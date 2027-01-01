"""The line that says where contracts are read from."""

from dash import Dash, Input, Output, ctx, dcc, html
from dash.development.base_component import Component

from clause_review.data.repository import PageRepository, Source

SOURCE_ID = "source"
SOURCE_TIMER_ID = "source-timer"

SOURCE_TEXTS = {
    Source.FILES: "Contracts are read from the files of this app. Databricks is not set up.",
    Source.STARTING: "Contracts are read from the files of this app until Databricks is ready.",
    Source.DATABRICKS: "Contracts are read from Databricks.",
    Source.COPY: (
        "Contracts are read from the files of this app, because Databricks cannot be used at the "
        "moment. The files have the same content."
    ),
}

_STARTING_SECONDS = 2
# Another visitor can be the one who notices that Databricks does not answer.
_SETTLED_SECONDS = 60


def source_line(source: Source) -> list[Component]:
    """Return the line and the timer that asks for a new one."""
    return [
        html.Span(SOURCE_TEXTS[source], id=SOURCE_ID),
        dcc.Interval(
            id=SOURCE_TIMER_ID, interval=_seconds(source) * 1000, disabled=source is Source.FILES
        ),
    ]


def keep_source_line_right(app: Dash, repository: PageRepository, contract_output: Input) -> None:
    """Renew the line when somebody opens the page or a contract, and by the timer.

    Args:
        app: The app with the line in its layout.
        repository: Says where contracts are read from.
        contract_output: A property that changes after a contract was read.
    """

    @app.callback(
        Output(SOURCE_ID, "children"),
        Output(SOURCE_TIMER_ID, "interval"),
        Input(SOURCE_TIMER_ID, "n_intervals"),
        contract_output,
    )
    def show_source(_ticks: int | None, _contract: str | None) -> tuple[str, int]:
        if ctx.triggered_id is None:  # The page was just opened.
            repository.prepare()
        source = repository.source()
        return SOURCE_TEXTS[source], _seconds(source) * 1000


def _seconds(source: Source) -> int:
    return _STARTING_SECONDS if source is Source.STARTING else _SETTLED_SECONDS
