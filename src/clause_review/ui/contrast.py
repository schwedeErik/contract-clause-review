"""Calculates how well a colour can be seen on another one, as WCAG 2 defines it.

https://www.w3.org/TR/WCAG22/#dfn-contrast-ratio
"""


def contrast_ratio(first: str, second: str) -> float:
    """Return the contrast of two colours written as `#rrggbb`, from 1 (equal) to 21.

    WCAG AA wants at least 4.5 for text and 3 for the marks of a chart.
    """
    darker, lighter = sorted((_luminance(first), _luminance(second)))
    return (lighter + 0.05) / (darker + 0.05)


def blend(colour: str, opacity: float, background: str) -> str:
    """Return the colour that is seen when a partly transparent one lies on a background."""
    mixed = (
        round(front * opacity + back * (1 - opacity))
        for front, back in zip(_channels(colour), _channels(background), strict=True)
    )
    return "#" + "".join(f"{channel:02x}" for channel in mixed)


def _luminance(colour: str) -> float:
    red, green, blue = (_linear(channel / 255) for channel in _channels(colour))
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _linear(channel: float) -> float:
    return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4


def _channels(colour: str) -> bytes:
    """Return red, green and blue.

    Raises:
        ValueError: If the colour is not written as `#rrggbb`.
    """
    if len(colour) != 7 or not colour.startswith("#"):
        raise ValueError(f"{colour} is not written as #rrggbb.")
    return bytes.fromhex(colour[1:])
