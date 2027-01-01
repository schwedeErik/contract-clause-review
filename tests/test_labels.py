from clause_review.domain.answers import Passage
from clause_review.domain.labels import CLAUSE_TYPES, Label, LabelCount, count_labels


def test_count_labels_tells_contracts_and_labels_apart() -> None:
    passage = Passage(text="May", start=0, end=3)
    labels = [
        Label("a", "Governing Law", passage),
        Label("a", "Governing Law", passage),
        Label("b", "Governing Law", passage),
    ]

    counts = {count.clause_type: count for count in count_labels(labels)}

    assert tuple(counts) == CLAUSE_TYPES
    assert counts["Governing Law"] == LabelCount("Governing Law", contracts=2, labels=3)
    assert counts["Renewal Term"] == LabelCount("Renewal Term", contracts=0, labels=0)
