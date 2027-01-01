"""Asks the published model about all contracts: `python -m clause_review.answer_contracts`."""

import hashlib
import json
import os
import sys
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import asdict
from pathlib import Path
from typing import Protocol

import duckdb

from clause_review.data.cuad import CuadError, fetch_archive, read_questions
from clause_review.data.parquet import read_contracts, write_answers
from clause_review.data.progress import Progress
from clause_review.domain.answers import Answer, Contract
from clause_review.domain.candidates import Reading, choose_answer
from clause_review.domain.settings import Settings
from clause_review.domain.windows import Token
from clause_review.model.archive import ARCHIVE_MD5, ModelArchiveError, read_model_files

DATA_FOLDER = Path("data")
MODEL_ARCHIVE = Path("models/roberta-base.zip")

# Raise this number when a change to the code gives other answers with the same settings.
# Otherwise an interrupted run would go on with the answers of the old code.
METHOD_VERSION = 1


class Model(Protocol):
    """What this command needs from a model."""

    def tokenize(self, text: str) -> list[Token]:
        """Split a contract into tokens."""
        ...

    def read(self, question: str, tokens: Sequence[Token]) -> list[Reading]:
        """Ask one question about a contract and return the scores for each window."""
        ...


class WrongPositionError(Exception):
    """A passage is not the text at its position in the contract."""


def identify_run(
    model_checksum: str,
    settings: Settings,
    questions: Mapping[str, str],
    contracts: Sequence[Contract],
) -> str:
    """Return an id that changes with everything that can change an answer."""
    content = [
        METHOD_VERSION,
        model_checksum,
        asdict(settings),
        dict(questions),
        [(contract.contract_id, contract.text) for contract in contracts],
    ]
    return hashlib.sha256(json.dumps(content, sort_keys=True).encode()).hexdigest()


def answer_all(
    model: Model,
    settings: Settings,
    questions: Mapping[str, str],
    contracts: Sequence[Contract],
    progress: Progress,
    report: Callable[[str], None] = print,
) -> list[Answer]:
    """Return one answer per contract and clause type, and ask only what `progress` lacks.

    Raises:
        WrongPositionError: If a passage is not the text at its position. Such an answer is not
            saved.
    """
    texts = {contract.contract_id: contract.text for contract in contracts}
    answers = {(answer.contract_id, answer.clause_type): answer for answer in progress.load()}
    for answer in answers.values():
        _require_exact_position(texts[answer.contract_id], answer)
    if answers:
        report(f"Continuing with {len(answers)} finished answers.")

    remaining = [
        contract
        for contract in contracts
        if any((contract.contract_id, clause_type) not in answers for clause_type in questions)
    ]
    for contract in _report_time_left(remaining, report):
        tokens = model.tokenize(contract.text)
        for clause_type, question in questions.items():
            if (contract.contract_id, clause_type) in answers:
                continue
            answer = _answer(model, settings, contract, tokens, clause_type, question)
            _require_exact_position(contract.text, answer)
            progress.save(answer)
            answers[contract.contract_id, clause_type] = answer

    return [
        answers[contract.contract_id, clause_type]
        for contract in contracts
        for clause_type in questions
    ]


def _report_time_left(
    contracts: Sequence[Contract], report: Callable[[str], None]
) -> Iterator[Contract]:
    """Yield the contracts and say after each one how long the others will take."""
    total = sum(len(contract.text) for contract in contracts)
    read = 0
    started = time.monotonic()
    for number, contract in enumerate(contracts, start=1):
        yield contract
        read += len(contract.text)
        minutes = (time.monotonic() - started) / 60 * (total - read) / read
        report(f"{contract.contract_id} done, {number} of {len(contracts)}. {minutes:.0f} min left")


def _answer(
    model: Model,
    settings: Settings,
    contract: Contract,
    tokens: Sequence[Token],
    clause_type: str,
    question: str,
) -> Answer:
    readings = model.read(question, tokens)
    passage, confidence = choose_answer(contract.text, tokens, readings, settings)
    return Answer(
        answer_id=f"{contract.contract_id}-{clause_type.lower().replace(' ', '-')}",
        contract_id=contract.contract_id,
        contract_title=contract.title,
        clause_type=clause_type,
        confidence=confidence,
        passage=passage,
    )


def _require_exact_position(text: str, answer: Answer) -> None:
    passage = answer.passage
    if passage and text[passage.start : passage.end] != passage.text:
        raise WrongPositionError(
            f"{answer.answer_id}: the contract has another text at {passage.start}-{passage.end}."
        )


def _read_threads() -> int | None:
    """Return the number in the environment variable `MODEL_THREADS`, or `None` if it is not set."""
    value = os.environ.get("MODEL_THREADS", "")
    if not value:
        return None
    if not value.isdecimal() or int(value) == 0:
        sys.exit(f"MODEL_THREADS must be a whole number from 1, got {value!r}.")
    return int(value)


def main() -> None:
    """Check the model, ask it about all contracts and write `data/answers.parquet`."""
    threads = _read_threads()
    try:
        from clause_review.model.roberta import CuadRoberta, limit_threads
    except ImportError as error:
        sys.exit(f"The model libraries are missing ({error}). Use `make answers`.")

    if threads:
        limit_threads(threads)
    settings = Settings()
    try:
        contracts = read_contracts(DATA_FOLDER / "contracts.parquet")
        cuad = DATA_FOLDER / "raw" / "cuad.zip"
        fetch_archive(cuad)
        questions = read_questions(cuad)
        model = CuadRoberta(read_model_files(MODEL_ARCHIVE), settings)
        run_id = identify_run(ARCHIVE_MD5, settings, questions, contracts)
        with Progress(DATA_FOLDER / "progress.duckdb", run_id) as progress:
            answers = answer_all(model, settings, questions, contracts, progress)
        write_answers(DATA_FOLDER / "answers.parquet", answers)
    except (CuadError, ModelArchiveError, WrongPositionError, duckdb.Error, OSError) as error:
        sys.exit(f"Could not answer the questions. {error}")
    found = sum(answer.passage is not None for answer in answers)
    print(f"Wrote {len(answers)} answers, {found} of them with a passage.")


if __name__ == "__main__":
    main()
