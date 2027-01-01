"""Runs the command's logic with an invented model."""

import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import duckdb
import pytest

from clause_review import answer_contracts
from clause_review.answer_contracts import (
    WrongPositionError,
    answer_all,
    identify_run,
    main,
)
from clause_review.data.parquet import read_contracts, write_answers, write_contracts
from clause_review.data.progress import Progress
from clause_review.data.scoring_input import read_answers
from clause_review.domain.answers import Answer, Contract, Passage
from clause_review.domain.candidates import Reading
from clause_review.domain.settings import Settings
from clause_review.domain.windows import Token, split_into_windows, split_words
from clause_review.model.archive import read_model_files

SETTINGS = Settings()
CONTRACTS = [
    Contract("a", "First", "🖋 Governed by the laws of Ireland. Ends in May."),
    Contract("b", "Second", "Either party may leave."),
]
QUESTIONS = {"Governing Law": "Ireland.", "Expiration Date": "May."}


class WordModel:
    """Finds the word that the question consists of, and stops after a number of questions."""

    def __init__(self, questions_until_stop: int | None = None) -> None:
        self.asked: list[str] = []
        self._until_stop = questions_until_stop

    def tokenize(self, text: str) -> list[Token]:
        self._words = [text[word.start : word.stop] for word in split_words(text)]
        return [Token(0, word.start, word.stop) for word in split_words(text)]

    def read(self, question: str, tokens: Sequence[Token]) -> list[Reading]:
        if len(self.asked) == self._until_stop:
            raise KeyboardInterrupt
        self.asked.append(question)
        readings = []
        for window in split_into_windows(len(tokens), size=4, stride=2):
            scores = [0.0, *(9.0 if self._words[i] == question else -9.0 for i in window)]
            readings.append(Reading(window, 1, scores, scores))
        return readings


def run(model: WordModel, folder: Path, run_id: str = "run") -> list[Answer]:
    with Progress(folder / "progress.duckdb", run_id) as progress:
        return answer_all(model, SETTINGS, QUESTIONS, CONTRACTS, progress, report=lambda _: None)


def test_every_question_gets_one_answer_with_its_position(tmp_path: Path) -> None:
    answers = run(WordModel(), tmp_path)

    assert [(a.answer_id, a.passage) for a in answers] == [
        ("a-governing-law", Passage("Ireland.", 26, 34)),
        ("a-expiration-date", Passage("May.", 43, 47)),
        ("b-governing-law", None),
        ("b-expiration-date", None),
    ]
    assert all(answer.confidence > 0.9 for answer in answers)


def test_an_interrupted_run_asks_only_what_is_missing(tmp_path: Path) -> None:
    complete = run(WordModel(), tmp_path / "complete")
    with pytest.raises(KeyboardInterrupt):
        run(WordModel(questions_until_stop=3), tmp_path / "interrupted")

    second = WordModel()
    answers = run(second, tmp_path / "interrupted")

    assert second.asked == ["May."]
    assert answers == complete


def test_a_finished_run_asks_nothing_again(tmp_path: Path) -> None:
    answers = run(WordModel(), tmp_path)

    assert run(WordModel(questions_until_stop=0), tmp_path) == answers


def test_runs_with_another_id_share_no_answers(tmp_path: Path) -> None:
    run(WordModel(), tmp_path, run_id="one")
    other = WordModel()

    run(other, tmp_path, run_id="two")

    assert len(other.asked) == 4


def test_the_run_id_changes_with_everything_that_changes_an_answer() -> None:
    changed = Contract("b", "Second", "Either party may leave!")
    ids = [
        identify_run("model", SETTINGS, QUESTIONS, CONTRACTS),
        identify_run("another model", SETTINGS, QUESTIONS, CONTRACTS),
        identify_run("model", replace(SETTINGS, stride=128), QUESTIONS, CONTRACTS),
        identify_run("model", SETTINGS, QUESTIONS | {"Governing Law": "Law?"}, CONTRACTS),
        identify_run("model", SETTINGS, QUESTIONS, [CONTRACTS[0], changed]),
    ]

    assert len(set(ids)) == len(ids)
    assert identify_run("model", Settings(), dict(QUESTIONS), list(CONTRACTS)) == ids[0]


def test_a_passage_at_the_wrong_position_stops_the_run(tmp_path: Path) -> None:
    wrong = Answer("a-governing-law", "a", "First", "Governing Law", 0.9, Passage("Irish", 2, 7))
    with Progress(tmp_path / "progress.duckdb", "run") as progress:
        progress.save(wrong)

    with pytest.raises(
        WrongPositionError, match="a-governing-law: The contract text at 2-7 is not"
    ):
        run(WordModel(), tmp_path)


def test_the_time_left_is_reported(tmp_path: Path) -> None:
    lines: list[str] = []
    with Progress(tmp_path / "progress.duckdb", "run") as progress:
        answer_all(WordModel(), SETTINGS, QUESTIONS, CONTRACTS, progress, lines.append)
        answer_all(WordModel(), SETTINGS, QUESTIONS, CONTRACTS, progress, lines.append)

    assert lines == [
        "a done, 1 of 2. 0 min left",
        "b done, 2 of 2. 0 min left",
        "Continuing with 4 finished answers.",
    ]


def test_answers_are_written_in_the_shared_format(tmp_path: Path) -> None:
    answers = run(WordModel(), tmp_path)

    write_answers(tmp_path / "answers.parquet", answers)

    written = duckdb.read_parquet(str(tmp_path / "answers.parquet"))
    assert dict(zip(written.columns, map(str, written.types), strict=True)) == {
        "answer_id": "VARCHAR",
        "contract_id": "VARCHAR",
        "clause_type": "VARCHAR",
        "confidence": "DOUBLE",
        "start": "BIGINT",
        "end": "BIGINT",
        "text": "VARCHAR",
    }
    assert [
        (question.contract_id, passage)
        for question, passage in read_answers(tmp_path / "answers.parquet")
    ] == [(answer.contract_id, answer.passage) for answer in answers]


def test_contracts_are_read_as_written(tmp_path: Path) -> None:
    write_contracts(tmp_path / "contracts.parquet", CONTRACTS[::-1])

    assert read_contracts(tmp_path / "contracts.parquet") == CONTRACTS


def test_the_command_explains_missing_model_libraries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setitem(sys.modules, "clause_review.model.roberta", None)

    with pytest.raises(SystemExit, match="Use `make answers`"):
        main()


@pytest.fixture
def threads(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """Prepare the command to run with the invented model, and return the thread limits it sets."""
    limits: list[int] = []
    libraries = SimpleNamespace(
        CuadRoberta=lambda files, settings: WordModel(), limit_threads=limits.append
    )
    monkeypatch.setitem(sys.modules, "clause_review.model.roberta", libraries)
    monkeypatch.delenv("MODEL_THREADS", raising=False)
    monkeypatch.setattr(answer_contracts, "DATA_FOLDER", tmp_path)
    monkeypatch.setattr(answer_contracts, "fetch_archive", lambda path: None)
    monkeypatch.setattr(answer_contracts, "read_questions", lambda path: QUESTIONS)
    monkeypatch.setattr(answer_contracts, "read_model_files", lambda path: None)
    write_contracts(tmp_path / "contracts.parquet", CONTRACTS)
    return limits


def test_the_command_writes_the_answers(
    tmp_path: Path,
    threads: list[int],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("MODEL_THREADS", "2")

    main()

    assert threads == [2]
    assert len(read_answers(tmp_path / "answers.parquet")) == 4
    assert "Wrote 4 answers, 2 of them with a passage." in capsys.readouterr().out


@pytest.mark.usefixtures("threads")
def test_the_command_stops_without_the_model_and_writes_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(answer_contracts, "read_model_files", read_model_files)
    monkeypatch.setattr(answer_contracts, "MODEL_ARCHIVE", tmp_path / "missing.zip")

    with pytest.raises(SystemExit, match=r"There is no file .*missing\.zip"):
        main()

    assert not (tmp_path / "answers.parquet").exists()


@pytest.mark.parametrize("value", ["0", "-1", "many", "1.5"])
def test_an_impossible_number_of_threads_is_refused(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("MODEL_THREADS", value)

    with pytest.raises(SystemExit, match="whole number from 1"):
        main()
