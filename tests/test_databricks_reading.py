"""Reads the real tables through the app's own path. Runs only if the settings exist.

`make compare-databricks` runs it and prints the times. It changes nothing in Databricks.
"""

import os
import time
from collections import Counter
from collections.abc import Callable
from contextlib import closing
from functools import partial
from importlib import import_module
from pathlib import Path
from statistics import median

import pytest

from clause_review.data.databricks import Settings, SettingsError
from clause_review.data.databricks_repository import DatabricksRepository
from clause_review.data.fallback_repository import PATIENCE_SECONDS
from clause_review.data.parquet_repository import ParquetRepository

DATA_FOLDER = Path(__file__).parent.parent / "data"


def workspace() -> Settings | None:
    try:
        return Settings.from_environment(os.environ)
    except SettingsError:
        return None


SETTINGS = workspace()


@pytest.mark.skipif(SETTINGS is None, reason="needs the DATABRICKS_ settings")
def test_real_tables_hold_what_the_files_hold_and_answer_in_time() -> None:
    assert SETTINGS is not None
    with closing(DatabricksRepository(SETTINGS)) as tables:
        compare_and_time(tables, ParquetRepository(DATA_FOLDER))


def compare_and_time(tables: DatabricksRepository, files: ParquetRepository) -> None:
    _, loading = timed(lambda: import_module("databricks.sql.client"))
    answers, connecting = timed(tables.list_answers)
    labels = tables.list_labels()
    digests = tables.contract_digests()
    assert answers == files.list_answers()
    assert Counter(labels) == Counter(files.list_labels())
    assert digests == files.contract_digests()

    from_tables, from_files = [], []
    for contract_id in digests:
        contract, seconds = timed(partial(tables.get_contract, contract_id))
        from_tables.append(seconds)
        same_contract, seconds = timed(partial(files.get_contract, contract_id))
        from_files.append(seconds)
        assert contract == same_contract

    print(
        f"The same in both sources: {len(answers)} answers, {len(labels)} labels, "
        f"{len(digests)} contracts"
    )
    print(f"Loading the connector: {loading:.1f} s")
    print(f"Connecting and the first query: {connecting:.1f} s")
    for source, times in (("Databricks", from_tables), ("the files", from_files)):
        print(
            f"One contract from {source}: median {median(times):.2f} s, slowest {max(times):.2f} s"
        )
    assert median(from_tables) < PATIENCE_SECONDS


def timed[T](call: Callable[[], T]) -> tuple[T, float]:
    """Return the result and the seconds it took."""
    start = time.monotonic()
    return call(), time.monotonic() - start
