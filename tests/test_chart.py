from clause_review.domain.answers import Answer, Passage
from clause_review.ui.chart import attention_chart, confidence_chart


def answer(clause_type: str, confidence: float, found: bool = True) -> Answer:
    passage = Passage("text", 0, 4) if found else None
    return Answer(f"{clause_type}-{confidence}", "c", "Title", clause_type, confidence, passage)


ANSWERS = [
    answer("Governing Law", 0.9),
    answer("Governing Law", 0.1),
    answer("Governing Law", 0.8, found=False),
    answer("Notice Period To Terminate Renewal", 0.4),
    answer("Notice Period To Terminate Renewal", 0.999, found=False),
    answer("Cap On Liability", 0.3, found=False),
]


def test_every_answer_is_a_dot_in_the_lane_of_its_result() -> None:
    found, not_found = confidence_chart(ANSWERS).data

    assert (found.name, list(found.x)) == ("Clause found", [0.9, 0.1, 0.4])
    assert (not_found.name, list(not_found.x)) == ("No clause found", [0.8, 0.999, 0.3])
    assert list(not_found.text) == ["80%", ">99%", "30%"]
    assert list(not_found.y) == [
        "Governing Law",
        "Notice Period To Terminate Renewal",
        "Cap On Liability",
    ]


def test_clause_type_whose_passages_have_the_lowest_median_is_on_top() -> None:
    axis = confidence_chart(ANSWERS).layout.yaxis

    assert axis.autorange == "reversed"
    assert list(axis.categoryarray) == [
        "Notice Period To Terminate Renewal",
        "Governing Law",
        "Cap On Liability",
    ]
    assert axis.ticktext[0] == "Notice Period To<br>Terminate Renewal"


def test_bars_count_missing_and_uncertain_answers_and_link_to_them() -> None:
    not_found, uncertain = attention_chart(ANSWERS).data
    clause_types = ["Notice Period To Terminate Renewal", "Governing Law", "Cap On Liability"]

    assert (not_found.name, uncertain.name) == ("No clause found", "Uncertain")
    assert list(not_found.y) == list(uncertain.y) == clause_types
    assert list(not_found.x) == [1, 1, 1]
    assert list(uncertain.x) == [1, 1, 1]
    assert not_found.customdata[1] == "/review?result=not-found&clause=Governing+Law"
    assert uncertain.customdata[2] == "/review?result=uncertain&clause=Cap+On+Liability"


def test_both_charts_have_the_clause_types_in_the_same_order() -> None:
    assert (
        attention_chart(ANSWERS).layout.yaxis.categoryarray
        == confidence_chart(ANSWERS).layout.yaxis.categoryarray
    )
