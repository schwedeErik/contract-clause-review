"""The look of all charts: fonts, colours and the style of each kind of mark.

A chart is made with `new_chart` and takes its marks from `MARKS`. It decides what is shown and
where, but sets no colour and no font of its own.
"""

from collections.abc import Sequence
from typing import Any

import plotly.graph_objects as go

from clause_review.ui.wording import FOUND, NOT_FOUND

# The same values as in assets/style.css. A test compares them.
FONT = "system-ui, sans-serif"
INK = "#1d2433"
PAPER = "#ffffff"

INVISIBLE = "rgba(0, 0, 0, 0)"
_GRID = "#e3e7ee"

# By meaning. The symbols differ too, so nobody has to rely on the colour. Less opacity would show
# better where marks overlap, but then the contrast on paper is too low.
MARKS: dict[str, dict[str, Any]] = {
    FOUND: {"color": "#1f5fbf", "symbol": "circle", "size": 6, "opacity": 0.8},
    NOT_FOUND: {"color": "#b45309", "symbol": "diamond-open", "size": 6, "opacity": 0.8},
}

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
            "title": {"standoff": 15},
        },
    }
)


def new_chart(traces: Sequence[Any]) -> go.Figure:
    """Return a figure with these traces in the look of all charts."""
    return go.Figure(traces, layout={"template": TEMPLATE})
