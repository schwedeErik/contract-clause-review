"""The look of the chart in the review planner. `viewer/src/ReviewPlanner.tsx` adds the data."""

import plotly.graph_objects as go

from clause_review.ui.chart_template import (
    BELOW_CURVE,
    CURVE,
    HANDLE,
    REFERENCE,
    REFERENCE_ON_MARK,
    STEM,
    name_vertical_axis,
    new_chart,
)


def planner_chart() -> go.Figure:
    """Return the chart with the traces that the component knows by name, without any data."""
    figure = new_chart(
        [
            go.Scatter(name="random", mode="lines", line=REFERENCE, hoverinfo="skip"),
            go.Scatter(BELOW_CURVE, name="checked", mode="lines", fill="tozeroy", hoverinfo="skip"),
            go.Scatter(
                name="random-checked", mode="lines", line=REFERENCE_ON_MARK, hoverinfo="skip"
            ),
            go.Scatter(
                name="curve",
                mode="lines",
                line=CURVE,
                hovertemplate="<b>%{x} answers</b><br>%{y} errors found<extra></extra>",
            ),
            go.Scatter(name="stem", mode="lines", line=STEM, hoverinfo="skip"),
            go.Scatter(
                name="point", mode="markers", marker=HANDLE, cliponaxis=False, hoverinfo="skip"
            ),
        ]
    )
    # The component places the slider by these margins, so they must not depend on the labels.
    figure.update_layout(hovermode="x", margin={"l": 40, "r": 16, "t": 32, "b": 52})
    figure.update_xaxes(
        title="Answers, least confident first", showgrid=False, showspikes=True, automargin=False
    )
    figure.update_yaxes(nticks=5, ticklabelstandoff=8, automargin=False)
    name_vertical_axis(figure, "Errors found")
    return figure
