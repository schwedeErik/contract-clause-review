from clause_review.domain.answers import Answer, Passage
from clause_review.ui.attention_chart import attention_chart


def answer(clause_type: str, confidence: float, found: bool = True) -> Answer:
    passage = Passage("text", 0, 4) if found else None
    return Answer(f"{clause_type}-{confidence}", "c", "Title", clause_type, confidence, passage)


ANSWERS = [
    answer("Governing Law", 0.9),
    answer("Governing Law", 0.1),
    answer("Governing Law", 0.8, found=False),
    answer("Renewal Term", 0.4),
    answer("Cap On Liability", 0.6, found=False),
]
# The lowest median confidence first, and the one without a passage last.
CLAUSE_TYPES = ["Renewal Term", "Governing Law", "Cap On Liability"]


def test_each_kind_has_a_column_with_a_bar_on_the_track_of_all_answers() -> None:
    chart = attention_chart(ANSWERS)
    track, not_found, _, other_track, uncertain, _ = chart.data

    assert (not_found.name, uncertain.name) == ("No clause found", "Uncertain")
    assert {trace.xaxis for trace in chart.data[:3]} == {"x"}
    assert {trace.xaxis for trace in chart.data[3:]} == {"x2"}
    assert all(list(trace.y) == CLAUSE_TYPES for trace in chart.data)
    assert list(chart.layout.yaxis.categoryarray) == CLAUSE_TYPES
    assert list(track.x) == list(other_track.x) == [1, 3, 1]
    assert list(not_found.x) == [0, 1, 1]
    assert list(uncertain.x) == [1, 1, 0]


def test_numbers_and_names_can_be_read_without_hovering() -> None:
    chart = attention_chart(ANSWERS)
    texts = [note.text for note in chart.layout.annotations]

    assert list(chart.data[0].text) == ["<b>0</b>", "<b>1</b>", "<b>1</b>"]
    assert texts == [*CLAUSE_TYPES, "<b>No clause found</b>", "<b>Uncertain</b>"]


def test_a_whole_row_links_to_its_answers_if_there_are_any() -> None:
    _, _, not_found, _, _, uncertain = attention_chart(ANSWERS).data

    assert list(not_found.customdata) == [
        None,
        "/review?result=not-found&clause=Governing+Law",
        "/review?result=not-found&clause=Cap+On+Liability",
    ]
    assert uncertain.customdata[0] == "/review?result=uncertain&clause=Renewal+Term"
    assert list(not_found.text)[:2] == [
        "<b>No clause found: 0 of 1</b>",
        "<b>No clause found: 1 of 3</b><br>Click to open them",
    ]
