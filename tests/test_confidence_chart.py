from clause_review.domain.answers import Answer, Passage
from clause_review.ui.confidence_chart import confidence_chart


def answer(clause_type: str, confidence: float, found: bool = True) -> Answer:
    passage = Passage("text", 0, 4) if found else None
    return Answer(f"{clause_type}-{confidence}", "c-1", "Title", clause_type, confidence, passage)


ANSWERS = [
    answer("Governing Law", 0.9),
    answer("Governing Law", 0.1),
    answer("Governing Law", 0.8, found=False),
    answer("Renewal Term", 0.4),
    answer("Renewal Term", 0.99999, found=False),
    answer("Cap On Liability", 0.3, found=False),
]


def test_every_answer_is_a_dot_in_the_row_of_its_clause_type() -> None:
    *_, found, not_found, _ = confidence_chart(ANSWERS).data

    assert (found.name, list(found.x)) == ("Clause found", [0.4, 0.1, 0.9])
    assert (not_found.name, list(not_found.x)) == ("No clause found", [1.0, 0.8, 0.3])
    assert [round(y) for y in found.y] == [0, 1, 1]
    assert [round(y) for y in not_found.y] == [0, 1, 2]
    assert list(not_found.text) == [">99%", "80%", "30%"]


def test_the_two_results_never_share_a_lane() -> None:
    answers = [answer("Law", number / 200, found=number % 2 == 0) for number in range(200)]
    *_, found, not_found, _ = confidence_chart(answers).data

    assert max(found.y) < min(not_found.y)


def test_dots_with_the_same_confidence_have_different_heights() -> None:
    *_, found, _, _ = confidence_chart([answer("Law", 0.5)] * 20).data

    assert len(set(found.y)) == 20


def test_each_dot_links_to_its_answer() -> None:
    *_, found, _, _ = confidence_chart(ANSWERS).data

    assert found.customdata[0] == "/review?clause=Renewal+Term&contract=c-1"


def test_rows_say_the_median_of_their_passages_and_mark_it() -> None:
    chart = confidence_chart(ANSWERS)
    medians = chart.data[-1]

    assert [note.text for note in chart.layout.annotations] == [
        *("Renewal Term", "Governing Law", "Cap On Liability"),
        *("<b>40%</b>", "<b>50%</b>", "<b>none</b>"),
        "Median",
    ]
    assert list(medians.x) == [0.4, 0.5]
    assert [round(y) for y in medians.y] == [0, 1]


def test_the_track_changes_where_answers_stop_being_uncertain() -> None:
    uncertain, others, *_ = confidence_chart(ANSWERS).data

    assert uncertain.base + uncertain.x[0] == others.base == 0.5
