"""Checks the Parquet files in the repository, which later steps rely on."""

import json
from collections.abc import Collection
from itertools import product
from pathlib import Path
from zipfile import ZipFile

import duckdb
import pytest

from clause_review.data.parquet_repository import ParquetRepository
from clause_review.data.scoring_input import read_answers, read_labels
from clause_review.domain.labels import CLAUSE_TYPES
from clause_review.domain.scoring import (
    Outcome,
    Question,
    judge_all,
    passages_by_question,
    tally,
    tally_by_clause_type,
)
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
    # The review planner counts answers and the list cuts at a confidence. They agree without ties.
    assert len({confidence for _, _, _, confidence, *_ in answers}) == len(answers)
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


def test_documents_say_how_many_errors_the_least_confident_answers_hold() -> None:
    repository = ParquetRepository(DATA_FOLDER)
    answers = sorted(repository.list_answers(), key=lambda answer: answer.confidence)
    outcomes = judge_all(
        ((Question(a.contract_id, a.clause_type), a.passage) for a in answers),
        repository.list_labels(),
    )
    results = (PROJECT / "docs" / "results.md").read_text(encoding="utf-8").replace("**", "")
    readme = " ".join((PROJECT / "README.md").read_text(encoding="utf-8").split())

    def quarter(clause_types: Collection[str]) -> tuple[int, int, int, int]:
        errors = [
            not outcomes[Question(answer.contract_id, answer.clause_type)].is_right
            for answer in answers
            if answer.clause_type in clause_types
        ]
        size = round(len(errors) / 4)
        return size, sum(errors), sum(errors[:size]), round(sum(errors) * size / len(errors))

    for clause_type in CLAUSE_TYPES:
        size, *numbers = quarter([clause_type])
        assert size == 26
        assert f"| {clause_type} | {' | '.join(map(str, numbers))} |" in results
    size, total, first, random = quarter(CLAUSE_TYPES)
    assert f"| All, {size} of 816 answers | {total} | {first} | {random} |" in results
    assert f"first {size} answers, a quarter, hold {first} of the {total} errors" in readme
    assert f"A random quarter would hold about {random}." in readme
    _, total, first, random = quarter(["Cap On Liability"])
    assert f"holds {first} of {total} errors, and a random one about {random}." in readme


def test_documents_say_how_many_wrong_passages_overlap_one_of_the_experts() -> None:
    answers = read_answers(DATA_FOLDER / "answers.parquet")
    labels = read_labels(DATA_FOLDER / "labels.parquet")
    outcomes = judge_all(answers, labels)
    marked = passages_by_question(labels)
    results = (PROJECT / "docs" / "results.md").read_text(encoding="utf-8")

    wrong = [(q, p) for q, p in answers if p and outcomes[q] is Outcome.WRONG_PASSAGE]
    near = sum(any(passage.overlaps(label) for label in marked[q]) for q, passage in wrong)

    assert near == 9
    assert f"Nine of the {len(wrong)} wrong passages overlap" in results
    assert f"The other {len(wrong) - near} are somewhere else" in results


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
