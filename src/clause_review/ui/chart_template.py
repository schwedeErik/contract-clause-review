"""The look of all charts: fonts, colours and the style of each kind of mark.

A chart is made with `new_chart` and takes the look of its marks from here. It decides what is shown
and where, but sets no colour and no font of its own.
"""

from collections.abc import Mapping, Sequence
from typing import Any

import plotly.graph_objects as go

from clause_review.ui.wording import FOUND, NOT_FOUND, UNCERTAIN

# The same font and the same colours as in assets/style.css. A test compares them.
FONT = '"Instrument Sans", system-ui, sans-serif'
LIGHT = {
    "ink": "#14171f",
    "ink-soft": "#525a6b",
    "panel": "#ffffff",
    "line": "#d9dde6",
    "track": "#e9ecf2",
    "found": "#2f5bea",
    "not-found": "#e2562f",
    "reference": "#8b93a5",
    "mark": "#ffd93b",
    "on-mark": "#1c1a10",
}
DARK = {
    "ink": "#e9ebf1",
    "ink-soft": "#a7aebd",
    "panel": "#1e222b",
    "line": "#353b48",
    "track": "#2c323e",
    "found": "#6a8af5",
    "not-found": "#e9683f",
    "reference": "#6d768a",
    "mark": "#ffd93b",
    "on-mark": "#1c1a10",
}
# Charts are made in the light colours, and the browser replaces them in the dark mode.
IN_DARK_MODE = {LIGHT[name]: DARK[name] for name in LIGHT}

INVISIBLE = "rgba(0, 0, 0, 0)"

# By meaning. The symbols differ too, so nobody has to rely on the colour. The edge in the colour of
# the panel keeps dots apart that lie on top of each other.
DOTS: dict[str, dict[str, Any]] = {
    FOUND: {
        "color": LIGHT["found"],
        "symbol": "circle",
        "size": 8,
        "line": {"color": LIGHT["panel"], "width": 1},
    },
    NOT_FOUND: {
        "color": LIGHT["not-found"],
        "symbol": "diamond",
        "size": 7,
        "line": {"color": LIGHT["panel"], "width": 1},
    },
}
# Each kind has a column of its own with its name above, so the colour alone never has to say it.
BARS: dict[str, dict[str, Any]] = {
    NOT_FOUND: {"color": LIGHT["not-found"]},
    UNCERTAIN: {"color": LIGHT["ink-soft"]},
}
# Behind other marks, to show how far they could reach.
TRACK: dict[str, Any] = {"color": LIGHT["track"]}
PALE_TRACK: dict[str, Any] = {"color": LIGHT["track"], "opacity": 0.55}
# Takes the click for the marks around it.
UNSEEN: dict[str, Any] = {"color": INVISIBLE}
# To compare other marks with.
REFERENCE: dict[str, Any] = {"color": LIGHT["reference"], "width": 2, "dash": "4px 5px"}
CURVE: dict[str, Any] = {"color": LIGHT["ink"], "width": 3}
# For errors, which are yellow in the bar with all answers too.
BELOW_CURVE: dict[str, Any] = {"fillcolor": LIGHT["mark"], "line": {"width": 0}}
REFERENCE_ON_MARK: dict[str, Any] = {**REFERENCE, "color": LIGHT["on-mark"]}
STEM: dict[str, Any] = {"color": LIGHT["ink"], "width": 1.5}
# Large, because it is there to be taken. It looks like the thumb of the slider below it.
HANDLE: dict[str, Any] = {
    "color": LIGHT["panel"],
    "symbol": "circle",
    "size": 20,
    "line": {"color": LIGHT["ink"], "width": 3},
}
# Across a lane of dots.
MEDIAN: dict[str, Any] = {
    "symbol": "line-ns",
    "size": 15,
    "line": {"color": LIGHT["ink"], "width": 3},
}
_SMALL = 13
_SOFT = {"color": LIGHT["ink-soft"], "size": _SMALL}


def line(name: str) -> dict[str, Any]:
    """Return the line that connects the dots of a result."""
    return {"color": DOTS[name]["color"], "width": 2.5}


def area(name: str) -> dict[str, Any]:
    """Return the look of a trace that fills the area around the line of a result."""
    return {"fillcolor": DOTS[name]["color"], "opacity": 0.13, "line": {"width": 0}}


def hollow(dot: dict[str, Any]) -> dict[str, Any]:
    """Return the dot without a filling. In all charts, that means weak evidence."""
    return {**dot, "color": LIGHT["panel"], "line": {"color": dot["color"], "width": 2}}


def evidence(dot: dict[str, Any], weak: Sequence[bool]) -> dict[str, Any]:
    """Return the look of several dots, hollow where the evidence is weak."""
    looks = [hollow(dot) if is_weak else dot for is_weak in weak]
    edges = [look["line"] for look in looks]
    return {
        **dot,
        "color": [look["color"] for look in looks],
        "line": {name: [edge[name] for edge in edges] for name in ("color", "width")},
    }


TEMPLATE = go.layout.Template(
    layout={
        "font": {"family": FONT, "color": LIGHT["ink"], "size": 14},
        "paper_bgcolor": LIGHT["panel"],
        "plot_bgcolor": LIGHT["panel"],
        "barcornerradius": 6,
        "showlegend": False,
        # The label does not take over the font from above. assets/style.css makes it round.
        "hoverlabel": {
            "bgcolor": LIGHT["ink"],
            "bordercolor": LIGHT["ink"],
            "font": {"family": FONT, "color": LIGHT["panel"], "size": 14},
            "align": "left",
            "showarrow": False,
        },
        "margin": {"l": 0, "r": 0, "t": 0, "b": 0},
        # Dragging and zooming would catch the finger of someone who scrolls the page.
        "dragmode": False,
        "xaxis": {
            "gridcolor": LIGHT["line"],
            "zeroline": False,
            "fixedrange": True,
            "automargin": True,
            "tickfont": _SOFT,
            "title": {"standoff": 12, "font": _SOFT},
            # The upright line from the cursor to a curve, for charts that turn it on.
            "spikecolor": LIGHT["reference"],
            "spikethickness": 1,
            "spikedash": "solid",
            "spikemode": "across",
        },
        "yaxis": {
            "gridcolor": LIGHT["line"],
            "zeroline": False,
            "fixedrange": True,
            "automargin": True,
            "tickfont": _SOFT,
        },
    }
)

# Before the browser knows the mode. Plotly would draw white paper with axes without it.
EMPTY_CHART: dict[str, Any] = {
    "data": [],
    "layout": {
        "paper_bgcolor": INVISIBLE,
        "plot_bgcolor": INVISIBLE,
        "xaxis": {"visible": False},
        "yaxis": {"visible": False},
    },
}


def new_chart(traces: Sequence[Any]) -> go.Figure:
    """Return a figure with these traces in the look of all charts."""
    return go.Figure(traces, layout={"template": TEMPLATE})


def name_rows(
    figure: go.Figure, heights: Mapping[str, float], values: Mapping[str, str] | None = None
) -> None:
    """Write names at these heights, above their rows, and values at the right edge of the chart.

    There, a long name has room on a small screen. Plotly can put the labels of an axis above their
    rows too, but then it hides the grid behind them.
    """
    figure.update_yaxes(visible=False)
    for name, height in heights.items():
        _write(figure, name, x=0, xref="paper", y=height)
    for name, value in (values or {}).items():
        _write(figure, f"<b>{value}</b>", y=heights[name], **_right_edge(figure))


def name_column(figure: go.Figure, name: str, axis: str) -> None:
    """Write a name above the plot, where this horizontal axis starts."""
    _write(figure, f"<b>{name}</b>", x=0, xref=f"{axis} domain", y=1, yref="paper", yshift=10)


def name_values(figure: go.Figure, name: str) -> None:
    """Write what the values of `name_rows` are, above them."""
    _write(figure, name, y=1, yref="paper", font=_SOFT, **_right_edge(figure))


def name_vertical_axis(figure: go.Figure, name: str) -> None:
    """Write the name of the vertical axis above it. Beside it, the name would have to be turned."""
    _write(figure, name, x=0, xref="paper", y=1, yref="paper", yshift=12, font=_SOFT)


def _right_edge(figure: go.Figure) -> dict[str, Any]:
    return {"x": 1, "xref": "paper", "xanchor": "right", "xshift": figure.layout.margin.r or 0}


def _write(figure: go.Figure, text: str, **place: Any) -> None:
    look = {"showarrow": False, "xanchor": "left", "yanchor": "bottom", "borderpad": 0}
    figure.add_annotation({**look, "font": {"size": _SMALL}, **place}, text=text)
