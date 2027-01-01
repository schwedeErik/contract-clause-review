"""Readable names for the contracts. Their titles in CUAD are mostly names of files."""

import csv
from pathlib import Path

_TABLE = Path(__file__).with_name("contract_names.csv")


def contract_names() -> dict[str, str]:
    """Return the name of each contract in the test set, by its title in CUAD."""
    with _TABLE.open(encoding="utf-8", newline="") as file:
        return {row["title"]: row["name"] for row in csv.DictReader(file)}
