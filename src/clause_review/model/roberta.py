"""Runs the published RoBERTa model with PyTorch. Needs the dependency group `model`."""

from collections.abc import Sequence
from io import BytesIO
from itertools import batched

import torch
from tokenizers import Tokenizer
from tokenizers.models import BPE
from tokenizers.pre_tokenizers import ByteLevel
from transformers import RobertaConfig, RobertaForQuestionAnswering

from clause_review.domain.candidates import Reading
from clause_review.domain.settings import Settings
from clause_review.domain.windows import Token, split_into_windows, split_words
from clause_review.model.archive import ModelFiles

# How many windows are read at once. It changes the speed, not the answers.
_BATCH_SIZES = {"cpu": 4, "cuda": 32}
# Saved by older versions of Transformers. It holds the numbers 0 to 513 and nothing learned.
_OBSOLETE_WEIGHT = "roberta.embeddings.position_ids"


def limit_threads(count: int) -> None:
    """Let PyTorch use this many threads, in the whole process."""
    torch.set_num_threads(count)


class CuadRoberta:
    """Reads contracts with the model and returns its raw scores.

    The input has the form RoBERTa was trained with: `<s> question </s></s> contract </s>`.
    """

    def __init__(self, files: ModelFiles, settings: Settings) -> None:
        """Load the tokenizer and the weights. Uses a graphics card if PyTorch finds one.

        Raises:
            RuntimeError: If the weights do not fit the model exactly.
        """
        self._settings = settings
        self._device = "cuda" if torch.cuda.is_available() else "cpu"
        self._tokenizer = Tokenizer(BPE(vocab=files.vocabulary, merges=files.merges))
        self._tokenizer.pre_tokenizer = ByteLevel(add_prefix_space=False)
        self._start = files.vocabulary["<s>"]
        self._end = files.vocabulary["</s>"]
        self._padding = files.vocabulary["<pad>"]

        # `weights_only` refuses a file that would run code while it is loaded.
        weights = torch.load(BytesIO(files.weights), map_location="cpu", weights_only=True)
        weights.pop(_OBSOLETE_WEIGHT, None)
        self._model = RobertaForQuestionAnswering(RobertaConfig.from_dict(files.config))
        self._model.load_state_dict(weights, strict=True)
        self._model.to(self._device).eval()

    def tokenize(self, text: str) -> list[Token]:
        """Split a contract into tokens that know the position of their word.

        Each word is split on its own, with a space before it, as in the authors' preprocessing.
        """
        words = split_words(text)
        encodings = self._tokenizer.encode_batch(
            [_with_space(text[word.start : word.stop]) for word in words]
        )
        return [
            Token(token_id, word.start, word.stop)
            for word, encoding in zip(words, encodings, strict=True)
            for token_id in encoding.ids
        ]

    def read(self, question: str, tokens: Sequence[Token]) -> list[Reading]:
        """Ask one question about a contract and return the scores for each window."""
        question_ids = self._tokenizer.encode(question).ids[: self._settings.max_question_tokens]
        before = [self._start, *question_ids, self._end, self._end]
        size = self._settings.max_input_tokens - len(before) - 1
        windows = split_into_windows(len(tokens), size, self._settings.stride)

        readings = []
        for batch in batched(windows, _BATCH_SIZES[self._device]):
            inputs = [
                [*before, *(tokens[index].token_id for index in window), self._end]
                for window in batch
            ]
            for window, (starts, ends) in zip(batch, self._scores(inputs), strict=True):
                readings.append(Reading(window, len(before), starts, ends))
        return readings

    def _scores(self, inputs: Sequence[list[int]]) -> list[tuple[list[float], list[float]]]:
        """Return the start and end scores of each input, with those of the padding.

        The original pads every input to the full length and ranks the scores of the padding with
        the others. They cannot become an answer, but they can use up places among the best.
        """
        length = self._settings.max_input_tokens
        input_ids = torch.tensor(
            [ids + [self._padding] * (length - len(ids)) for ids in inputs], device=self._device
        )
        with torch.inference_mode():
            output = self._model(
                input_ids=input_ids, attention_mask=(input_ids != self._padding).long()
            )
        return list(zip(output.start_logits.tolist(), output.end_logits.tolist(), strict=True))


def _with_space(word: str) -> str:
    """Put a space before a word, unless it starts with another space, such as a no-break space."""
    return word if word[0].isspace() else f" {word}"
