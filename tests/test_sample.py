import pytest

from clause_review.data.sample import SampleRepository
from clause_review.domain.answers import mark_passage


def test_every_sample_passage_is_in_its_contract() -> None:
    repository = SampleRepository()
    answers = repository.list_answers()

    found = [answer.passage for answer in answers if answer.passage is not None]
    text = repository.get_contract(answers[0].contract_id).text

    assert len(found) == 3
    assert [mark_passage(text, passage).marked for passage in found] == [p.text for p in found]


def test_sample_shows_an_answer_without_a_clause() -> None:
    assert any(answer.passage is None for answer in SampleRepository().list_answers())


def test_unknown_contract_is_an_error() -> None:
    with pytest.raises(KeyError, match="other"):
        SampleRepository().get_contract("other")
