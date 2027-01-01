"""The look of all charts: fonts, colours and the style of each kind of mark.

A chart is made with `new_chart` and takes its marks from `DOTS` or `BARS`. It decides what is
shown and where, but sets no colour and no font of its own.
"""

from collections.abc import Sequence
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
    "found": "#2f55d4",
    "not-found": "#b8480b",
    "reference": "#8b93a5",
}
DARK = {
    "ink": "#e9ebf1",
    "ink-soft": "#a7aebd",
    "panel": "#1e222b",
    "line": "#353b48",
    "found": "#6a8af5",
    "not-found": "#dc7430",
    "reference": "#6d768a",
}
# Charts are made in the light colours, and the browser replaces them in the dark mode.
IN_DARK_MODE = {LIGHT[name]: DARK[name] for name in LIGHT}

INVISIBLE = "rgba(0, 0, 0, 0)"

# By meaning. The symbols and patterns differ too, so nobody has to rely on the colour. Less opacity
# would show better where dots overlap, but then the contrast on the panel is too low.
DOTS: dict[str, dict[str, Any]] = {
    FOUND: {"color": LIGHT["found"], "symbol": "circle", "size": 7, "opacity": 0.8},
    NOT_FOUND: {"color": LIGHT["not-found"], "symbol": "diamond", "size": 7, "opacity": 0.8},
}
BARS: dict[str, dict[str, Any]] = {
    NOT_FOUND: {"color": LIGHT["not-found"]},
    UNCERTAIN: {
        "color": LIGHT["ink-soft"],
        "pattern": {
            "shape": "/",
            "fillmode": "overlay",
            "fgcolor": LIGHT["panel"],
            "size": 6,
            "solidity": 0.25,
        },
    },
}
# Behind other marks, to compare them with.
REFERENCE: dict[str, Any] = {"color": LIGHT["reference"]}


def hollow(dot: dict[str, Any]) -> dict[str, Any]:
    """Return the dot without a filling. In all charts, that means weak evidence."""
    return {**dot, "symbol": f"{dot['symbol']}-open"}


FEW_ANSWERS = hollow({"color": LIGHT["ink-soft"], "symbol": "circle", "size": 7})

TEMPLATE = go.layout.Template(
    layout={
        "font": {"family": FONT, "color": LIGHT["ink"], "size": 13},
        "paper_bgcolor": LIGHT["panel"],
        "plot_bgcolor": LIGHT["panel"],
        "barcornerradius": 3,
        # The label does not take over the font from above.
        "hoverlabel": {
            "bgcolor": LIGHT["panel"],
            "bordercolor": LIGHT["ink"],
            "font": {"family": FONT, "color": LIGHT["ink"], "size": 13},
        },
        "margin": {"l": 8, "r": 8, "t": 8, "b": 8},
        # Dragging and zooming would catch the finger of someone who scrolls the page.
        "dragmode": False,
        "legend": {
            "orientation": "h",
            "x": 0,
            "y": 1.02,
            "yanchor": "bottom",
            "itemclick": False,
            "itemdoubleclick": False,
        },
        "xaxis": {
            "gridcolor": LIGHT["line"],
            "zeroline": False,
            "fixedrange": True,
            "automargin": True,
            "title": {"standoff": 15},
        },
        "yaxis": {
            "gridcolor": LIGHT["line"],
            "zeroline": False,
            "fixedrange": True,
            "automargin": True,
            "ticklabelstandoff": 6,
            "title": {"standoff": 15},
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
