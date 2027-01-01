"""Reads the real tables through the app's own path. Runs only if the settings exist.

`make compare-databricks` runs it and prints the times. It changes nothing in Databricks.
"""

import os
import time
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
    files, tables = ParquetRepository(DATA_FOLDER), DatabricksRepository(SETTINGS)

    start = time.monotonic()
    answers = tables.list_answers()
    first = time.monotonic() - start
    digests = tables.contract_digests()

    assert answers == files.list_answers()
    assert digests == files.contract_digests()

    seconds = []
    for contract_id in digests:
        start = time.monotonic()
        contract = tables.get_contract(contract_id)
        seconds.append(time.monotonic() - start)
        assert contract == files.get_contract(contract_id)

    print(f"{len(answers)} answers and {len(digests)} contracts are the same in both sources.")
    print(f"Connecting and the first query: {first:.1f} s")
    print(f"One contract: median {median(seconds):.2f} s, slowest {max(seconds):.2f} s")
    assert median(seconds) < PATIENCE_SECONDS
