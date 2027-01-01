import pytest

from clause_review.ui.contrast import blend, contrast_ratio
from tests.page_colours import page_colours


@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ("#000000", "#ffffff", 21),
        ("#ffffff", "#000000", 21),
        ("#1f5fbf", "#1f5fbf", 1),
        # The lightest grey that WCAG AA allows for text on white, and the next one.
        ("#767676", "#ffffff", 4.54),
        ("#777777", "#ffffff", 4.48),
        # One channel each, so that a mix-up of the channels is noticed.
        ("#ff0000", "#ffffff", 4.00),
        ("#00ff00", "#ffffff", 1.37),
        ("#0000ff", "#ffffff", 8.59),
    ],
)
def test_contrast_ratio_matches_known_values(first: str, second: str, expected: float) -> None:
    assert contrast_ratio(first, second) == pytest.approx(expected, abs=0.005)


def test_blending_shows_the_background_through_a_transparent_colour() -> None:
    assert blend("#000000", 1, "#ffffff") == "#000000"
    assert blend("#000000", 0, "#ffffff") == "#ffffff"
    assert blend("#ff0000", 0.6, "#ffffff") == "#ff6666"


@pytest.mark.parametrize("colour", ["red", "#fff", "1f5fbf0", "#1f5fbf80"])
def test_other_ways_to_write_a_colour_are_refused(colour: str) -> None:
    with pytest.raises(ValueError, match="is not written as #rrggbb"):
        contrast_ratio(colour, "#ffffff")


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize(
    ("front", "backgrounds", "least"),
    [
        ("ink", ["page", "panel", "raised", "selected"], 4.5),
        ("ink-soft", ["page", "panel", "raised", "selected"], 4.5),
        ("link", ["page", "panel", "raised"], 4.5),
        ("good", ["panel", "selected"], 4.5),
        ("bad", ["panel", "selected"], 4.5),
        ("on-mark", ["mark"], 4.5),
        # The frames of fields and buttons, and the focus.
        ("control", ["panel"], 3),
        ("link", ["page", "panel", "selected"], 3),
    ],
)
def test_colours_of_the_page_can_be_told_apart_in_both_modes(
    mode: str, front: str, backgrounds: list[str], least: float
) -> None:
    colours = page_colours(mode)

    for background in backgrounds:
        assert contrast_ratio(colours[front], colours[background]) >= least, background
