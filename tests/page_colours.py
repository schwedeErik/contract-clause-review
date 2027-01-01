"""Reads the colours of the page from its style sheet."""

import re
from pathlib import Path

from clause_review import ui

STYLE = (Path(str(ui.__file__)).parent / "assets" / "style.css").read_text(encoding="utf-8")


def page_colours(mode: str) -> dict[str, str]:
    """Return the colours of a mode by name, with those that both modes share."""
    (own,) = re.findall(rf':root\[data-mode="{mode}"\] \{{(.*?)\}}', STYLE, re.DOTALL)
    return dict(re.findall(r"--([a-z-]+): (#[0-9a-f]{6});", _shared() + own))


def _shared() -> str:
    return STYLE[STYLE.index(":root {") : STYLE.index(":root,")]
