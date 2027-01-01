"""How the model is asked. The values are the ones the CUAD authors used."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    """The settings of `run.sh` and the defaults of `train.py` by the authors of CUAD.

    https://github.com/TheAtticusProject/cuad/tree/67faa0e6023b04fcaae6cc09497ab00e5d63a2a2
    """

    max_input_tokens: int = 512
    """What the model reads at once: question, special tokens and a window of the contract."""

    stride: int = 256
    """How many tokens of the contract lie between the starts of two windows."""

    max_question_tokens: int = 64
    """Longer questions lose their end, as they did when the model was trained."""

    max_answer_tokens: int = 512

    best_candidates: int = 20
    """How many starts, ends and finally whole candidates stay in the running."""
