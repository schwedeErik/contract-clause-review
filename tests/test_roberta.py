"""Runs the real tokenizer and network code with a tiny model that has random weights.

Skipped without the dependency group `model`. `make check-model` installs it and runs these tests.
"""

import json
from collections.abc import Callable
from io import BytesIO
from pathlib import Path

import pytest

from clause_review.domain.candidates import choose_answer
from clause_review.domain.settings import Settings
from clause_review.model.archive import ModelFiles

torch = pytest.importorskip("torch")
transformers = pytest.importorskip("transformers")
pre_tokenizers = pytest.importorskip("tokenizers.pre_tokenizers")

from clause_review.model.roberta import CuadRoberta  # noqa: E402 (needs the libraries above)

SETTINGS = Settings(max_input_tokens=32, stride=8, max_question_tokens=6)
QUESTION = "Which law applies?"
TEXT = "🖋 Müller\r\n\r\nGoverned by the \u00a0laws of Ireland 🇮🇪. Ends in May."


@pytest.fixture
def files() -> ModelFiles:
    """Return a model whose tokens are single bytes, except for one merged pair."""
    names = ["<s>", "<pad>", "</s>", *sorted(pre_tokenizers.ByteLevel.alphabet()), "Ġl"]
    config = {
        "vocab_size": len(names),
        "hidden_size": 8,
        "num_hidden_layers": 1,
        "num_attention_heads": 2,
        "intermediate_size": 8,
        "max_position_embeddings": SETTINGS.max_input_tokens + 2,
        "type_vocab_size": 1,
        "pad_token_id": 1,
    }
    torch.manual_seed(0)
    network = transformers.RobertaForQuestionAnswering(transformers.RobertaConfig(**config))
    # The published file comes from an older version, which also saved the positions.
    positions = {"roberta.embeddings.position_ids": torch.arange(34)}
    return ModelFiles(
        config=json.loads(json.dumps(config)),
        vocabulary={name: number for number, name in enumerate(names)},
        merges=[("Ġ", "l")],
        weights=saved(network.state_dict() | positions),
    )


def saved(content: object) -> bytes:
    buffer = BytesIO()
    torch.save(content, buffer)
    return buffer.getvalue()


def changed(files: ModelFiles, weights: bytes) -> ModelFiles:
    return ModelFiles(files.config, files.vocabulary, files.merges, weights)


def test_every_token_has_the_position_of_its_whole_word(files: ModelFiles) -> None:
    tokens = CuadRoberta(files, SETTINGS).tokenize(TEXT)

    words = list(dict.fromkeys(TEXT[token.start : token.end] for token in tokens))
    assert words == [
        *("🖋", "Müller", "Governed", "by", "the", "\u00a0laws"),
        *("of", "Ireland", "🇮🇪.", "Ends", "in", "May."),
    ]
    # The pen takes a space and four bytes, so five tokens share its place.
    assert [(token.start, token.end) for token in tokens[:6]] == [(0, 1)] * 5 + [(2, 8)]


def test_a_word_that_starts_with_a_no_break_space_gets_no_second_space(files: ModelFiles) -> None:
    first = CuadRoberta(files, SETTINGS).tokenize("\u00a0law")[0]

    assert first.token_id != files.vocabulary["Ġ"]


def test_the_input_has_the_form_of_the_training_data(
    files: ModelFiles, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = CuadRoberta(files, SETTINGS)
    tokens = model.tokenize(TEXT)
    inputs: list[list[int]] = []
    scores = model._scores

    def record(batch: list[list[int]]) -> list[tuple[list[float], list[float]]]:
        inputs.extend(batch)
        return scores(batch)

    monkeypatch.setattr(model, "_scores", record)

    readings = model.read(QUESTION, tokens)

    vocabulary = files.vocabulary
    question = [vocabulary[letter] for letter in "Which"] + [vocabulary["Ġl"]]
    for reading, ids in zip(readings, inputs, strict=True):
        assert ids == [
            vocabulary["<s>"],
            *question,
            vocabulary["</s>"],
            vocabulary["</s>"],
            *(tokens[index].token_id for index in reading.window),
            vocabulary["</s>"],
        ]
        assert ids[reading.offset] == tokens[reading.window.start].token_id
    assert max(map(len, inputs)) == SETTINGS.max_input_tokens


def test_scores_lead_to_a_passage_of_the_contract(files: ModelFiles) -> None:
    model = CuadRoberta(files, SETTINGS)
    text = TEXT * 3
    tokens = model.tokenize(text)

    readings = model.read(QUESTION, tokens)
    finding = choose_answer(text, tokens, readings, SETTINGS)

    assert len(readings) > 8, "more than one batch"
    assert all(len(reading.start_scores) == 32 for reading in readings)
    assert 0 < finding.confidence <= 1
    if finding.passage:
        assert text[finding.passage.start : finding.passage.end] == finding.passage.text


def test_padding_does_not_change_the_scores_of_a_short_contract(files: ModelFiles) -> None:
    roomy = Settings(max_input_tokens=32, stride=8, max_question_tokens=6)
    tight = Settings(max_input_tokens=16, stride=4, max_question_tokens=6)
    (padded,) = CuadRoberta(files, roomy).read(QUESTION, CuadRoberta(files, roomy).tokenize("May"))
    (bare,) = CuadRoberta(files, tight).read(QUESTION, CuadRoberta(files, tight).tokenize("May"))

    assert padded.start_scores[:14] == pytest.approx(bare.start_scores[:14], abs=1e-5)
    assert padded.end_scores[:14] == pytest.approx(bare.end_scores[:14], abs=1e-5)


class RunsCode:
    """An object that would create a file while it is loaded."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def __reduce__(self) -> tuple[Callable[[Path], None], tuple[Path]]:
        return Path.touch, (self.path,)


def test_weights_that_contain_code_are_refused(files: ModelFiles, tmp_path: Path) -> None:
    trap = tmp_path / "executed"

    with pytest.raises(Exception, match="Weights only load failed"):
        CuadRoberta(changed(files, saved({"weight": RunsCode(trap)})), SETTINGS)

    assert not trap.exists()


def test_weights_that_do_not_fit_are_refused(files: ModelFiles) -> None:
    with pytest.raises(RuntimeError, match="Missing key"):
        CuadRoberta(changed(files, saved({})), SETTINGS)
