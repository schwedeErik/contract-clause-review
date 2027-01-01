"""Prints how often the model is wrong: `python -m clause_review.score [folder]`."""

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from clause_review.data.rows import DataFileError
from clause_review.data.scoring_input import read_answers, read_labels
from clause_review.domain.scoring import (
    AnswerCountError,
    Outcome,
    Tally,
    judge_all,
    tally,
    tally_by_clause_type,
)

_ERRORS = [outcome for outcome in Outcome if not outcome.is_right]


def main(arguments: Sequence[str] | None = None) -> None:
    """Score the answers in a folder against the expert labels and print the error rates."""
    parser = argparse.ArgumentParser(description="Score the model's answers.")
    parser.add_argument(
        "folder",
        nargs="?",
        type=Path,
        default=Path("data"),
        help="folder with answers.parquet and labels.parquet (default: data)",
    )
    folder: Path = parser.parse_args(arguments).folder
    try:
        outcomes = judge_all(
            answers=read_answers(folder / "answers.parquet"),
            labels=read_labels(folder / "labels.parquet"),
        )
    except (DataFileError, AnswerCountError) as error:
        sys.exit(f"Cannot score the answers. {error}")
    print(error_table(tally_by_clause_type(outcomes), total=tally(outcomes.values())))


def error_table(by_clause_type: dict[str, Tally], total: Tally) -> str:
    """Return the error rates as a text table with one line per clause type and one for all.

    "Baseline" is the error rate of a model that always says "no clause found".
    """
    header = [
        "Clause type",
        "Answers",
        "Error rate",
        "Baseline",
        *(kind.value.capitalize() for kind in _ERRORS),
    ]
    rows = [header]
    for name, group in [*by_clause_type.items(), ("All", total)]:
        kinds = [str(group.counts[kind]) for kind in _ERRORS]
        rates = [f"{rate:.1%}" for rate in (group.error_rate, group.error_rate_of_no_clause)]
        rows.append([name, str(group.answers), *rates, *kinds])

    widths = [max(len(cell) for cell in column) for column in zip(*rows, strict=True)]
    return "\n".join(
        "  ".join(
            [name.ljust(widths[0])]
            + [cell.rjust(width) for cell, width in zip(numbers, widths[1:], strict=True)]
        )
        for name, *numbers in rows
    )


if __name__ == "__main__":
    main()
