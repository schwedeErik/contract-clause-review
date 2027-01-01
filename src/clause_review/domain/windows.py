"""Cuts a contract into words and overlapping windows, because the model reads 512 tokens at once.

The rules are those of the SQuAD preprocessing in Hugging Face Transformers 4.3, which the authors
of CUAD used: `transformers/data/processors/squad.py`.
"""

import re
from collections.abc import Sequence
from typing import NamedTuple

# Only these five characters separate words. A no-break space, for example, is part of a word.
_WORD = re.compile("[^ \t\r\n\u202f]+")


class Token(NamedTuple):
    """A word, or a part of a word, as the model reads it.

    `start` and `end` are the position of the whole word in the contract, as Python string indexes
    with `end` exclusive. So an answer never cuts a word, and never a character that takes several
    tokens.
    """

    token_id: int
    start: int
    end: int


def split_words(text: str) -> list[range]:
    """Return the positions of the words of a text, except for words without a visible character."""
    return [range(*match.span()) for match in _WORD.finditer(text) if match[0].strip()]


def split_into_windows(token_count: int, size: int, stride: int) -> list[range]:
    """Return the token positions of each window.

    Every window has `size` tokens, except for the last one, which ends with the contract. A text
    that fits into one window gets one window, and a text without tokens gets none.

    Raises:
        ValueError: If tokens between two windows would be skipped.
    """
    if not 0 < stride <= size:
        raise ValueError(f"A stride of {stride} does not fit windows of {size} tokens.")
    windows: list[range] = []
    while not windows or windows[-1].stop < token_count:
        start = len(windows) * stride
        windows.append(range(start, min(start + size, token_count)))
    return windows if token_count else []


def window_with_most_context(position: int, windows: Sequence[range]) -> int:
    """Return the index of the window that shows the most text around a token.

    Windows overlap, so the model sees most tokens twice. What counts is the shorter of the two
    sides, because a token at the edge of a window lacks the text that explains it. Equal context
    goes to the earlier window.
    """

    def context(index: int) -> float:
        window = windows[index]
        if position not in window:
            return -1
        # The small bonus for longer windows is part of the original rule.
        shorter_side = min(position - window.start, window.stop - 1 - position)
        return shorter_side + 0.01 * len(window)

    return max(range(len(windows)), key=context)
