# 6. The review planner is a component that uses Plotly.js directly

Status: accepted

## Context

The overview says how many answers are wrong, but not what somebody with little time should do about
it. The review planner answers that: a point on a curve sets how many answers a person checks, a
sentence says how many errors they find, and a link opens these answers. The point has to follow the
mouse or a finger without a delay, and the same has to work with the keyboard.

![The wireframe: a sentence with the result, a curve with a point that can be moved, a slider, a menu for the clause type and a link, for a laptop and a phone](../images/wireframe-review-planner.png)

## Options

1. **A graph and a slider by Dash, with a callback in Python.** The least code. But each step of the
   slider is a request, and the free host has a tenth of a processor.
2. **A graph and a slider by Dash, with clientside callbacks.** No requests. But the state is spread
   over the properties of five components, and the logic is JavaScript without types. Dragging the
   point would need code that finds the graph through its ID.
3. **A component in `viewer/`.** State, drawing and dragging are one unit with types and tests. It
   has to draw the chart by itself.

## Decision

Option 3.

- **Python gives the look, the component gives the data.** `planner_chart.py` makes a figure without
  data from the shared template. The component fills its traces by name. So the chart has the same
  fonts and colours as the others, and the dark mode works in the same way.
- **The component uses the Plotly.js that Dash has loaded,** because a second copy would add more
  than a megabyte to each visit.
- **The calculation is in `reviewPlan.ts`, without React.** Python only sends the confidences of the
  right and the wrong answers of each clause type.
- **The component handles the dragging itself.** Plotly can move a shape, but not along a curve. A
  finger that moves up or down still scrolls the page, and then the point goes back to its place.
- **The slider is a normal form field.** It is as wide as the chart, so its thumb is always below the
  point. Screen readers get the sentence as its value, and the chart is hidden from them.
- **The link names the highest confidence and not the number of answers.** The list can then filter
  by it, and the address works without the planner.

## Consequences

- An update of Dash can bring another version of Plotly.js. The browser tests draw and drag the real
  chart, so they would notice a change.
- The component draws nothing unless Dash has a graph of its own on the same page, because Dash loads
  Plotly.js only for that.
- Two answers with the same confidence could not be told apart by the link. There are none, and a
  test fails if that changes.
- The names in the link are in `ReviewPlanner.tsx` and in `filters.py`. A browser test follows it.
