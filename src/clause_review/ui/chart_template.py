"""The look of all charts: fonts, colours and the style of each kind of mark.

A chart is made with `new_chart` and takes its marks from `DOTS` or `BARS`. It decides what is
shown and where, but sets no colour and no font of its own.
"""

from collections.abc import Sequence
from typing import Any

import plotly.graph_objects as go

from clause_review.ui.wording import FOUND, NOT_FOUND, UNCERTAIN

# The same values as in assets/style.css. A test compares them.
FONT = "system-ui, sans-serif"
INK = "#1d2433"
INK_SOFT = "#4a5468"
PAPER = "#ffffff"

INVISIBLE = "rgba(0, 0, 0, 0)"
_GRID = "#e3e7ee"

_BLUE = "#1f5fbf"
_ORANGE = "#b45309"

# By meaning. The symbols and patterns differ too, so nobody has to rely on the colour. Less opacity
# would show better where dots overlap, but then the contrast on paper is too low.
DOTS: dict[str, dict[str, Any]] = {
    FOUND: {"color": _BLUE, "symbol": "circle", "size": 6, "opacity": 0.8},
    NOT_FOUND: {"color": _ORANGE, "symbol": "diamond", "size": 6, "opacity": 0.8},
}
BARS: dict[str, dict[str, Any]] = {
    NOT_FOUND: {"color": _ORANGE},
    UNCERTAIN: {
        "color": INK_SOFT,
        "pattern": {
            "shape": "/",
            "fillmode": "overlay",
            "fgcolor": PAPER,
            "size": 6,
            "solidity": 0.25,
        },
    },
}
# Behind other marks, to compare them with.
REFERENCE: dict[str, Any] = {"color": "#8590a3"}


def hollow(dot: dict[str, Any]) -> dict[str, Any]:
    """Return the dot without a filling. In all charts, that means weak evidence."""
    return {**dot, "symbol": f"{dot['symbol']}-open"}


FEW_ANSWERS = hollow({"color": INK_SOFT, "symbol": "circle", "size": 6})

TEMPLATE = go.layout.Template(
    layout={
        "font": {"family": FONT, "color": INK},
        "paper_bgcolor": PAPER,
        "plot_bgcolor": PAPER,
        # The label does not take over the font from above.
        "hoverlabel": {
            "bgcolor": PAPER,
            "bordercolor": INK,
            "font": {"family": FONT, "color": INK},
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
            "gridcolor": _GRID,
            "zeroline": False,
            "fixedrange": True,
            "automargin": True,
            "title": {"standoff": 15},
        },
        "yaxis": {
            "gridcolor": _GRID,
            "zeroline": False,
            "fixedrange": True,
            "automargin": True,
            "ticklabelstandoff": 6,
            "title": {"standoff": 15},
        },
    }
)


def new_chart(traces: Sequence[Any]) -> go.Figure:
    """Return a figure with these traces in the look of all charts."""
    return go.Figure(traces, layout={"template": TEMPLATE})
