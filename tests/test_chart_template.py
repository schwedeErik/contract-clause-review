"""Checks the look of all charts, also of those that are added later."""

import ast
import json
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from clause_review import ui
from clause_review.ui.chart_template import (
    BARS,
    DARK,
    DOTS,
    FEW_ANSWERS,
    FONT,
    IN_DARK_MODE,
    LIGHT,
    REFERENCE,
    TEMPLATE,
    hollow,
    new_chart,
)
from clause_review.ui.contrast import blend, contrast_ratio
from tests.page_colours import STYLE, page_colours

UI_FOLDER = Path(str(ui.__file__)).parent
OTHER_MODULES = [path for path in UI_FOLDER.rglob("*.py") if path.name != "chart_template.py"]

COLOUR = re.compile(r"#([0-9a-f]{3,4}){1,2}|(rgb|hsl|hsv)a?\(.*\)", re.IGNORECASE)
STYLE_NAME = re.compile(
    r"colou?r|font|family|opacity|(\b|_)templates?($|\.default$)", re.IGNORECASE
)


# What the browser makes of a light colour in each mode.
MODES = [pytest.param({}, id="light"), pytest.param(IN_DARK_MODE, id="dark")]


@pytest.mark.parametrize("colours", MODES)
def test_text_can_be_read(colours: dict[str, str]) -> None:
    layout = TEMPLATE.layout

    for text, background in [
        (layout.font.color, layout.paper_bgcolor),
        (layout.font.color, layout.plot_bgcolor),
        (layout.hoverlabel.font.color, layout.hoverlabel.bgcolor),
    ]:
        shown = colours.get(text, text), colours.get(background, background)
        assert contrast_ratio(*shown) >= 4.5


@pytest.mark.parametrize("colours", MODES)
@pytest.mark.parametrize("mark", [*DOTS.values(), *BARS.values(), REFERENCE, FEW_ANSWERS])
def test_marks_can_be_seen(mark: dict[str, Any], colours: dict[str, str]) -> None:
    colour, panel = (colours.get(name, name) for name in (mark["color"], LIGHT["panel"]))

    assert contrast_ratio(blend(colour, mark.get("opacity", 1), panel), panel) >= 3


def test_every_colour_of_a_chart_has_one_for_the_dark_mode() -> None:
    marks = [*DOTS.values(), *BARS.values(), REFERENCE, FEW_ANSWERS]
    used = re.findall(r"#[0-9a-f]{6}", json.dumps([TEMPLATE.to_plotly_json(), marks]))

    assert used
    assert set(used) <= set(IN_DARK_MODE)
    # Two names with the same light colour could not get different dark ones.
    assert len(IN_DARK_MODE) == len(LIGHT) == len(DARK)


@pytest.mark.parametrize("mark", [mark for mark in BARS.values() if "pattern" in mark])
def test_a_pattern_lies_on_the_colour_of_its_bar(mark: dict[str, Any]) -> None:
    # Otherwise Plotly draws only the lines of the pattern, and white lines cannot be seen.
    assert mark["pattern"].get("fillmode") == "overlay"


@pytest.mark.parametrize("marks", [DOTS, BARS])
def test_marks_differ_in_more_than_their_colour(marks: dict[str, dict[str, Any]]) -> None:
    without_colour = [{**mark, "color": None} for mark in marks.values()]

    assert all(without_colour.count(mark) == 1 for mark in without_colour)


def test_only_weak_evidence_is_hollow() -> None:
    assert not any(dot["symbol"].endswith("-open") for dot in DOTS.values())
    assert hollow(DOTS["Clause found"])["symbol"] == "circle-open"
    assert FEW_ANSWERS["symbol"] == "circle-open"


@pytest.mark.parametrize(("mode", "colours"), [("light", LIGHT), ("dark", DARK)])
def test_charts_and_page_have_the_same_colours(mode: str, colours: dict[str, str]) -> None:
    page = page_colours(mode)

    assert {name: colours[name] for name in ("ink", "ink-soft", "panel", "line")} == {
        name: page[name] for name in ("ink", "ink-soft", "panel", "line")
    }


def test_charts_and_page_have_the_same_font() -> None:
    assert f"--font: {FONT};" in STYLE


def test_all_text_has_the_same_font() -> None:
    assert TEMPLATE.layout.font.family == TEMPLATE.layout.hoverlabel.font.family == FONT


def test_a_new_chart_has_the_template() -> None:
    assert new_chart([]).layout.template == TEMPLATE


@pytest.mark.parametrize("path", OTHER_MODULES, ids=lambda path: path.stem)
def test_no_other_module_sets_the_look_of_a_chart(path: Path) -> None:
    assert list(own_styles(path.read_text(encoding="utf-8"))) == []


@pytest.mark.parametrize(
    "code",
    [
        'x = "#1f5fbf"',
        'x = {"fill": "rgba(0, 0, 0, 0.5)"}',
        'go.Bar(marker={"color": "red"})',
        'go.Bar(marker_color="red")',
        'figure.update_layout(title={"font": {"size": 20}})',
        'figure.update_layout(template="plotly_dark")',
        "go.Figure(traces)",
        "px.bar(data)",
        "make_subplots(2, 1)",
        'figure.layout.plot_bgcolor = "red"',
        'pio.templates.default = "plotly_dark"',
        "go.Bar(marker_opacity=0.2)",
        'go.Bar(marker={**DOTS[name], "opacity": 0.2})',
    ],
)
def test_the_search_finds_a_style_outside_the_template(code: str) -> None:
    assert list(own_styles(code))


@pytest.mark.parametrize(
    "code",
    [
        'go.Bar(marker=BARS["found"])',
        'go.Box(line={"color": INVISIBLE})',
        'go.Bar(hovertemplate="%{x}")',
        "def chart() -> go.Figure: ...",
        "new_chart(traces)",
    ],
)
def test_the_search_accepts_styles_from_the_template(code: str) -> None:
    assert list(own_styles(code)) == []


def own_styles(code: str) -> Iterator[str]:
    """Yield each place where code sets a colour or a font, or makes a figure without template."""
    for node in ast.walk(ast.parse(code)):
        settings: list[tuple[str, ast.expr]] = []
        match node:
            case ast.Constant(value=str(text)) if COLOUR.fullmatch(text):
                yield f"line {node.lineno}: {text}"
            case ast.Dict(keys=keys, values=values):
                settings = [
                    (key.value, value)
                    for key, value in zip(keys, values, strict=True)
                    if isinstance(key, ast.Constant) and isinstance(key.value, str)
                ]
            case ast.Assign(targets=targets, value=value):
                settings = [
                    (ast.unparse(target), value)
                    for target in targets
                    if isinstance(target, ast.Attribute)
                ]
            case ast.Call(func=function, keywords=keywords):
                settings = [(word.arg, word.value) for word in keywords if word.arg]
                called = ast.unparse(function)
                if called.endswith(("Figure", "make_subplots")) or called.startswith("px."):
                    yield f"line {node.lineno}: {called}"
        for name, value in settings:
            if STYLE_NAME.search(name) and any(
                isinstance(part, ast.Constant) for part in ast.walk(value)
            ):
                yield f"line {value.lineno}: {name}"
