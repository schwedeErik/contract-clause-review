"""Reads rows from Parquet files and checks the passages in them."""

from pathlib import Path
from typing import Any

import duckdb

from clause_review.data.repository import RepositoryError
from clause_review.domain.answers import Passage


class DataFileError(RepositoryError):
    """A data file is missing, unreadable or has content that cannot be right."""


def read_rows(query: str, *paths: Path, **values: str) -> list[tuple[Any, ...]]:
    """Run a query over Parquet files and return its rows.

    The query names the files `$file1`, `$file2` and so on, in the order of `paths`, and the
    values by their keywords. Each call opens a database of its own in memory, so it is safe to call
    from several threads and after the fork of a server process.

    Raises:
        DataFileError: If a file is missing or the query does not fit its content.
    """
    for path in paths:
        if not path.is_file():
            raise DataFileError(f"There is no file {path}.")
    files = {f"file{number}": str(path) for number, path in enumerate(paths, start=1)}
    try:
        # More threads would only cost memory: the files are small and the host has one processor.
        with duckdb.connect(config={"threads": 1}) as connection:
            return connection.execute(query, files | values).fetchall()
    except duckdb.Error as error:
        names = " and ".join(str(path) for path in paths)
        raise DataFileError(f"Cannot read {names}: {error}") from error


def parse_passage(start: int | None, end: int | None, text: str | None) -> Passage | None:
    """Return the passage of a row, `None` if the row has none.

    Raises:
        ValueError: If only a part of the passage is there or the parts do not fit together.
    """
    if start is None and end is None and text is None:
        return None
    if start is None or end is None or text is None:
        raise ValueError("Start, end and text must be all there or all missing.")
    return Passage(text=text, start=start, end=end)
