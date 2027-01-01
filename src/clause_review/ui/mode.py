"""The light and the dark mode. `assets/mode.js` applies them in the browser."""

from collections.abc import Iterable
from typing import Any

import plotly.graph_objects as go
from dash import ClientsideFunction, Dash, Input, Output, State, dcc, html
from dash.development.base_component import Component

from clause_review.ui.chart_template import EMPTY_CHART, IN_DARK_MODE

# assets/mode.js uses this one as well.
MODE_ID = "mode"
MODE_SWITCH_ID = "mode-switch"
_CHART_COLOURS_ID = "chart-colours"
# Dash would load it at the end of the page, which is too late.
MODE_SCRIPT = "mode.js"


def mode_switch() -> list[Component]:
    """Return the switch, and what the browser needs to change the charts."""
    state: dict[str, Any] = {"aria-checked": "false"}
    return [
        html.Button(
            "Dark mode",
            id=MODE_SWITCH_ID,
            className="switch mode-switch",
            type="button",
            role="switch",
            **state,
        ),
        dcc.Store(id=MODE_ID),
        dcc.Store(id=_CHART_COLOURS_ID, data=IN_DARK_MODE),
    ]


def chart_in_both_modes(figure: go.Figure, component_id: str, height: str) -> Component:
    """Return a graph that stays empty until the browser has chosen the colours of the figure."""
    return html.Div(
        [
            dcc.Graph(
                id=component_id,
                figure=EMPTY_CHART,
                responsive=True,
                config={"displayModeBar": False},
                # Plotly takes the height from here, a class comes too late.
                style={"height": height},
            ),
            light_figure(figure, component_id),
        ]
    )


def light_figure(figure: go.Figure, component_id: str) -> Component:
    """Return the store from which `follow_mode` takes the figure of a component."""
    return dcc.Store(id=_figure_id(component_id), data=figure)


def follow_mode(app: Dash, chart_ids: Iterable[str]) -> None:
    """Connect the switch and the charts with the mode, and load both fonts and mode early."""
    app.index_string = app.index_string.replace("{%favicon%}", _head(app))
    _in_browser(app, "choose", Output(MODE_ID, "data"), Input(MODE_SWITCH_ID, "n_clicks"))
    _in_browser(app, "isDark", Output(MODE_SWITCH_ID, "aria-checked"), Input(MODE_ID, "data"))
    for chart_id in chart_ids:
        _in_browser(
            app,
            "colour",
            Output(chart_id, "figure"),
            Input(MODE_ID, "data"),
            State(_figure_id(chart_id), "data"),
            State(_CHART_COLOURS_ID, "data"),
        )


def _head(app: Dash) -> str:
    fonts = [
        f'<link rel="preload" href="{app.get_asset_url(f"fonts/{name}.woff2")}" as="font" '
        'type="font/woff2" crossorigin>'
        for name in ("instrument-sans", "source-serif-4")
    ]
    return "\n".join(
        [
            f'<script src="{app.get_asset_url(MODE_SCRIPT)}"></script>',
            f'<link rel="icon" href="{app.get_asset_url("icon.svg")}" type="image/svg+xml">',
            *fonts,
        ]
    )


def _in_browser(app: Dash, function: str, *arguments: Input | Output | State) -> None:
    app.clientside_callback(  # type: ignore[no-untyped-call]  # Dash ships it without types.
        ClientsideFunction("mode", function), *arguments
    )


def _figure_id(chart_id: str) -> str:
    return f"{chart_id}-figure"
