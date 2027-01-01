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
    BELOW_CURVE,
    CURVE,
    DARK,
    DOTS,
    FONT,
    HANDLE,
    IN_DARK_MODE,
    LIGHT,
    MEDIAN,
    REFERENCE,
    REFERENCE_ON_MARK,
    STEM,
    TEMPLATE,
    TRACK,
    area,
    hollow,
    line,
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
        (layout.xaxis.tickfont.color, layout.paper_bgcolor),
        (layout.yaxis.tickfont.color, layout.paper_bgcolor),
        (layout.xaxis.title.font.color, layout.paper_bgcolor),
    ]:
        shown = colours.get(text, text), colours.get(background, background)
        assert contrast_ratio(*shown) >= 4.5


@pytest.mark.parametrize("colours", MODES)
@pytest.mark.parametrize("background", [LIGHT["panel"], TRACK["color"]], ids=["panel", "track"])
@pytest.mark.parametrize("mark", [*DOTS.values(), *BARS.values(), MEDIAN["line"]])
def test_marks_can_be_seen(mark: dict[str, Any], background: str, colours: dict[str, str]) -> None:
    shown = [colours.get(name, name) for name in (mark["color"], background)]

    assert contrast_ratio(*shown) >= 3


@pytest.mark.parametrize("colours", MODES)
def test_lines_can_be_seen_through_the_areas_behind_them(colours: dict[str, str]) -> None:
    panel = colours.get(LIGHT["panel"], LIGHT["panel"])
    backgrounds = [panel]
    for name in DOTS:
        look = area(name)
        front = colours.get(look["fillcolor"], look["fillcolor"])
        backgrounds.append(blend(front, look["opacity"], panel))

    for name in DOTS:
        front = colours.get(line(name)["color"], line(name)["color"])
        assert min(contrast_ratio(front, back) for back in backgrounds) >= 3
    reference = colours.get(REFERENCE["color"], REFERENCE["color"])
    assert contrast_ratio(reference, panel) >= 3


@pytest.mark.parametrize("colours", MODES)
def test_the_curve_and_its_point_can_be_seen(colours: dict[str, str]) -> None:
    def contrast(front: str, back: str) -> float:
        return contrast_ratio(colours.get(front, front), colours.get(back, back))

    # The curve and the upright line are the edge of the area, so one of their sides is the panel.
    for mark in (CURVE, STEM, HANDLE["line"]):
        assert contrast(mark["color"], LIGHT["panel"]) >= 3
    assert contrast(HANDLE["line"]["color"], HANDLE["color"]) >= 3
    assert contrast(REFERENCE_ON_MARK["color"], BELOW_CURVE["fillcolor"]) >= 3


def test_every_colour_of_a_chart_has_one_for_the_dark_mode() -> None:
    marks = [*DOTS.values(), *BARS.values(), TRACK, REFERENCE, MEDIAN, *map(area, DOTS)]
    marks += [CURVE, BELOW_CURVE, REFERENCE_ON_MARK, STEM, HANDLE]
    used = re.findall(r"#[0-9a-f]{6}", json.dumps([TEMPLATE.to_plotly_json(), marks]))

    assert used
    assert set(used) <= set(IN_DARK_MODE)
    # Two names with the same light colour could not get different dark ones.
    assert len(IN_DARK_MODE) == len(LIGHT) == len(DARK)


def test_dots_differ_in_more_than_their_colour() -> None:
    # Bars have a column of their own for each kind, with its name above.
    assert len({dot["symbol"] for dot in DOTS.values()}) == len(DOTS)


def test_weak_evidence_is_hollow() -> None:
    dot = DOTS["Clause found"]

    assert hollow(dot)["color"] == TEMPLATE.layout.paper_bgcolor
    assert hollow(dot)["line"]["color"] == dot["color"]
    assert hollow(dot)["symbol"] == dot["symbol"]


@pytest.mark.parametrize(("mode", "colours"), [("light", LIGHT), ("dark", DARK)])
def test_charts_and_page_have_the_same_colours(mode: str, colours: dict[str, str]) -> None:
    page = page_colours(mode)

    assert colours == {name: page[name] for name in colours}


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
