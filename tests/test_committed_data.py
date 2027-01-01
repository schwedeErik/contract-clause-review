"""Checks the Parquet files in the repository, which later steps rely on."""

import json
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import duckdb
import pytest

from clause_review.data.scoring_input import read_answers, read_labels
from clause_review.domain.labels import CLAUSE_TYPES
from clause_review.domain.scoring import Outcome, judge_all, tally, tally_by_clause_type
from clause_review.prepare_data import EXPECTED_CONTRACTS

PROJECT = Path(__file__).parent.parent
DATA_FOLDER = PROJECT / "data"
MODEL_ARCHIVE = PROJECT / "models" / "roberta-base.zip"


def test_every_committed_label_is_in_its_contract() -> None:
    contracts = duckdb.read_parquet(str(DATA_FOLDER / "contracts.parquet")).fetchall()
    labels = duckdb.read_parquet(str(DATA_FOLDER / "labels.parquet")).fetchall()
    texts = {contract_id: text for contract_id, _, text in contracts}

    assert len(texts) == len(contracts) == EXPECTED_CONTRACTS
    assert {clause_type for _, clause_type, *_ in labels} == set(CLAUSE_TYPES)
    assert all(texts[contract_id][start:end] == text for contract_id, _, start, end, text in labels)


def test_every_question_has_one_committed_answer_that_is_in_its_contract() -> None:
    contracts = duckdb.read_parquet(str(DATA_FOLDER / "contracts.parquet")).fetchall()
    answers = duckdb.read_parquet(str(DATA_FOLDER / "answers.parquet")).fetchall()
    texts = {contract_id: text for contract_id, _, text in contracts}

    assert sorted(
        (contract_id, clause_type) for _, contract_id, clause_type, *_ in answers
    ) == sorted(product(texts, CLAUSE_TYPES))
    assert len({answer_id for answer_id, *_ in answers}) == len(answers) == 816
    assert all(0 < confidence <= 1 for _, _, _, confidence, *_ in answers)
    passages = [(row[1], *row[4:]) for row in answers if row[6] is not None]
    assert passages
    assert all(texts[contract_id][start:end] == text for contract_id, start, end, text in passages)


def test_documents_have_the_numbers_of_the_committed_answers() -> None:
    answers = read_answers(DATA_FOLDER / "answers.parquet")
    passages = dict(answers)
    outcomes = judge_all(answers, read_labels(DATA_FOLDER / "labels.parquet"))
    total = tally(outcomes.values())
    kinds = (Outcome.WRONG_PASSAGE, Outcome.MISSED_CLAUSE, Outcome.FALSE_FIND)
    results = (PROJECT / "docs" / "results.md").read_text(encoding="utf-8").replace("**", "")
    readme = (PROJECT / "README.md").read_text(encoding="utf-8")

    for name, group in [*tally_by_clause_type(outcomes).items(), ("All", total)]:
        rates = f"{group.error_rate:.1%} | {group.error_rate_of_no_clause:.1%}"
        counts = " | ".join(str(group.counts[kind]) for kind in kinds)
        assert f"| {name} | {rates} | {counts} |" in results

    nothing = [outcomes[question] for question, passage in passages.items() if passage is None]
    assert f"{sum(o.is_right for o in nothing)} of {len(nothing)}" in results
    assert f"| {total.errors} ({total.error_rate:.1%}) |" in readme
    for count in (total.answers, *(total.counts[kind] for kind in kinds)):
        assert f"| {count} |" in readme


@pytest.mark.skipif(
    not MODEL_ARCHIVE.exists(), reason="needs the model archive, see docs/results.md"
)
def test_the_committed_answers_are_those_the_authors_published() -> None:
    """The archive of the model contains the authors' own results for the same contracts."""
    with ZipFile(MODEL_ARCHIVE) as archive:
        texts = json.loads(archive.read("roberta-base/predictions_.json"))
        candidates = json.loads(archive.read("roberta-base/nbest_predictions_.json"))
    answers = duckdb.execute(
        f"""SELECT title || '__' || clause_type, answers.text, confidence
        FROM '{DATA_FOLDER}/answers.parquet' AS answers
        JOIN '{DATA_FOLDER}/contracts.parquet' USING (contract_id)"""
    ).fetchall()

    assert len(answers) == 816
    for question, text, confidence in answers:
        published = texts[question]
        # The authors join words with single spaces. An empty text is "no clause found".
        assert " ".join((text or "").split()) == " ".join(published.split())
        (probability,) = (c["probability"] for c in candidates[question] if c["text"] == published)
        assert confidence == pytest.approx(probability, abs=0.01)
