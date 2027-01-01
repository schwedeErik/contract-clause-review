"""Checks the Parquet files in the repository, which later steps rely on."""

from pathlib import Path

import duckdb

from clause_review.domain.labels import CLAUSE_TYPES
from clause_review.prepare_data import EXPECTED_CONTRACTS

DATA_FOLDER = Path(__file__).parent.parent / "data"


def test_every_committed_label_is_in_its_contract() -> None:
    contracts = duckdb.read_parquet(str(DATA_FOLDER / "contracts.parquet")).fetchall()
    labels = duckdb.read_parquet(str(DATA_FOLDER / "labels.parquet")).fetchall()
    texts = {contract_id: text for contract_id, _, text in contracts}

    assert len(texts) == len(contracts) == EXPECTED_CONTRACTS
    assert {clause_type for _, clause_type, *_ in labels} == set(CLAUSE_TYPES)
    assert all(texts[contract_id][start:end] == text for contract_id, _, start, end, text in labels)
