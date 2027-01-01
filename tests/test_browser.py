"""Follows the paths from the overview to the list, the passage and the decision in a browser."""

from collections.abc import Iterator
from itertools import combinations
from threading import Thread
from typing import Literal
from urllib.parse import parse_qs, urlsplit

import pytest
from axe_playwright_python.sync_playwright import Axe
from playwright.sync_api import Browser, FloatRect, Locator, Page, Request, expect, sync_playwright
from werkzeug.serving import make_server

from clause_review.data.parquet_repository import ParquetRepository
from clause_review.domain.answers import Answer
from clause_review.domain.scoring import Outcome, Question, judge_all, question_of
from clause_review.ui.app import create_app
from clause_review.ui.chart_template import DARK, LIGHT
from tests.page_colours import page_colours


@pytest.fixture(scope="module")
def url(repository: ParquetRepository) -> Iterator[str]:
    server = make_server("127.0.0.1", 0, create_app(repository).server, threaded=True)
    thread = Thread(target=server.serve_forever)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    thread.join()
    server.server_close()


@pytest.fixture(scope="module")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


type Mode = Literal["light", "dark"]


def open_overview(browser: Browser, url: str, width: int = 1280, mode: Mode = "light") -> Page:
    page = browser.new_page(viewport={"width": width, "height": 800}, color_scheme=mode)
    page.goto(url)
    expect(page.locator("#attention-chart .bars").first).to_be_visible()
    expect(page.locator("#confidence-chart .points").first).to_be_visible()
    expect(page.locator(".planner-chart .point")).to_be_visible()
    return page


def open_review(browser: Browser, url: str, width: int = 1280, mode: Mode = "light") -> Page:
    page = browser.new_page(viewport={"width": width, "height": 800}, color_scheme=mode)
    page.goto(f"{url}/review")
    expect(page.get_by_role("gridcell").first).to_be_visible()
    return page


def attention_panel(page: Page) -> Locator:
    """Return the panel with the bars. Its table has the same order as the chart."""
    return page.locator("section").filter(has=page.locator("#attention-chart"))


def first_clause_type(page: Page) -> str:
    """Return the name of the top row in the chart with the bars."""
    return attention_panel(page).locator("tbody th").first.text_content() or ""


def count(answers: dict[str, Answer], clause_type: str, uncertain: bool) -> int:
    return sum(
        answer.confidence < 0.5 if uncertain else answer.passage is None
        for answer in answers.values()
        if answer.clause_type == clause_type
    )


def test_a_click_in_the_row_of_a_bar_shows_its_answers(
    browser: Browser, url: str, answers: dict[str, Answer]
) -> None:
    page = open_overview(browser, url)
    clause_type = first_clause_type(page)
    # The second column is "Uncertain", and its track comes first.
    track = page.locator("#attention-chart .subplot.x2y .trace.bars").first.locator("path").first
    shown = f"{count(answers, clause_type, uncertain=True)} of 816 answers"

    for _ in range(2):  # The same bar must work again after going back.
        track.scroll_into_view_if_needed()
        box = track.bounding_box()
        assert box is not None
        # Far behind the end of the bar, because a short bar is hard to hit.
        page.mouse.click(box["x"] + box["width"] * 0.9, box["y"] + box["height"] / 2)
        expect(page.get_by_text(shown)).to_be_visible()
        expect(page.locator("#clause-type-filter")).to_contain_text(clause_type)
        expect(page.locator("#result-filter")).to_contain_text("Uncertain, below 50%")
        expect(page).to_have_title("Review - Contract clause review")
        page.go_back()
        expect(page.locator("#review")).to_be_hidden()
        expect(track).to_be_visible()


def test_a_click_on_a_dot_opens_its_answer(
    browser: Browser, url: str, answers: dict[str, Answer]
) -> None:
    page = open_overview(browser, url)
    clause_type = first_clause_type(page)
    lowest = min(
        (a for a in answers.values() if a.clause_type == clause_type and a.passage is not None),
        key=lambda answer: answer.confidence,
    )
    dot = page.locator("#confidence-chart .scatterlayer .points path").first
    dot.scroll_into_view_if_needed()
    box = dot.bounding_box()
    assert box is not None
    middle = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    page.mouse.move(*middle)
    label = page.locator("#confidence-chart .hovertext")
    expect(label).to_contain_text(f"Confidence {lowest.confidence:.0%}")
    page.mouse.click(*middle)

    expect_shown(page, lowest)
    expect(page.get_by_text("1 of 816 answers", exact=True)).to_be_visible()


def test_dragging_the_point_counts_the_errors_and_opens_these_answers(
    browser: Browser, url: str, repository: ParquetRepository, answers: dict[str, Answer]
) -> None:
    page = open_overview(browser, url)
    requests = Requests(page)
    point = page.locator(".planner-chart .point")
    slider = page.get_by_role("slider", name="Answers to check")
    expect(page.get_by_text(planned(repository, 204))).to_be_visible()

    point.scroll_into_view_if_needed()
    across, down = middle(point)
    page.mouse.move(across, down)
    page.mouse.down()
    page.mouse.move(across + 150, down + 20, steps=5)
    page.mouse.move(across + 300, down + 20, steps=5)
    page.mouse.up()

    # As many answers as the slider says, and its thumb is below the point.
    checked = int(slider.input_value())
    assert 204 < checked < 816
    expect(page.get_by_text(planned(repository, checked))).to_be_visible()
    assert middle(point)[0] == pytest.approx(across + 300, abs=2)
    assert requests.sent == []

    page.get_by_role("link", name=f"Open these {checked} answers").click()
    shown = page.get_by_text(f"{checked} of 816 answers, the least confident ones")
    expect(shown).to_be_visible()
    last = sorted(answer.confidence for answer in answers.values())[checked - 1]
    grid = page.locator(".ag-root")
    assert grid.get_attribute("aria-rowcount") == str(checked + 1)  # With the header.
    assert parse_qs(urlsplit(page.url).query) == {"up-to": [str(last)]}

    page.get_by_role("button", name="Clear filters").click()
    expect(page.get_by_text("816 answers", exact=True)).to_be_visible()


def test_keyboard_plans_the_review_of_one_clause_type(
    browser: Browser, url: str, repository: ParquetRepository
) -> None:
    page = open_overview(browser, url)
    menu = page.get_by_role("combobox", name="Clause type")
    menu.focus()
    menu.select_option("Governing Law")
    expect(page.get_by_text(planned(repository, 26, "Governing Law"))).to_be_visible()
    page.keyboard.press("Tab")
    slider = page.get_by_role("slider", name="Answers to check")
    expect(slider).to_be_focused()

    page.keyboard.press("ArrowRight")

    expect(page.get_by_text(planned(repository, 27, "Governing Law"))).to_be_visible()
    expect(slider).to_have_attribute("aria-valuetext", planned(repository, 27, "Governing Law"))
    page.keyboard.press("Tab")
    page.keyboard.press("Enter")
    expect(page.get_by_text("27 of 816 answers, the least confident ones")).to_be_visible()
    expect(page.locator("#clause-type-filter")).to_contain_text("Governing Law")


def test_a_finger_on_the_chart_moves_the_point_or_scrolls_the_page(
    browser: Browser, url: str
) -> None:
    context = browser.new_context(viewport={"width": 375, "height": 700}, has_touch=True)
    page = context.new_page()
    page.goto(url)
    chart = page.locator(".planner-chart")
    expect(chart.locator(".point")).to_be_visible()
    slider = page.get_by_role("slider", name="Answers to check")

    def swipe(right: int, down: int) -> None:
        chart.evaluate("element => element.scrollIntoView({block: 'center'})")
        across, height = middle(chart)
        touch = context.new_cdp_session(page)
        for step in range(11):
            place = {"x": across + right * step / 10, "y": height + down * step / 10}
            touch.send(
                "Input.dispatchTouchEvent",
                {"type": "touchMove" if step else "touchStart", "touchPoints": [place]},
            )
        touch.send("Input.dispatchTouchEvent", {"type": "touchEnd", "touchPoints": []})

    swipe(0, 0)
    chosen = int(slider.input_value())
    assert 350 < chosen < 390  # The labels on the left move the middle of the chart.

    before = page.evaluate("scrollY")
    swipe(0, -150)
    page.wait_for_function("before => Math.abs(scrollY - before) > 50", arg=before)
    expect(slider).to_have_value(str(chosen))

    swipe(60, 0)
    assert int(slider.input_value()) > chosen + 100
    context.close()


def planned(repository: ParquetRepository, checked: int, clause_type: str | None = None) -> str:
    """Return the sentence for the answers with the lowest confidence, counted once more."""
    answers = repository.list_answers()
    outcomes = judge_all(
        ((Question(a.contract_id, a.clause_type), a.passage) for a in answers),
        repository.list_labels(),
    )
    errors = [
        not outcomes[Question(answer.contract_id, answer.clause_type)].is_right
        for answer in sorted(answers, key=lambda answer: answer.confidence)
        if clause_type in (None, answer.clause_type)
    ]
    return f"Check {checked} answers and find {sum(errors[:checked])} of {sum(errors)} errors"


def middle(place: Locator) -> tuple[float, float]:
    box = place.bounding_box()
    assert box is not None
    return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2


def test_keyboard_sets_a_filter_from_the_overview_and_clears_it(
    browser: Browser, url: str, answers: dict[str, Answer]
) -> None:
    page = open_overview(browser, url)
    row = page.get_by_role("row").filter(has_text="Governing Law")

    attention_panel(page).get_by_text("Show as a table").focus()
    page.keyboard.press("Enter")
    row.get_by_role("link").first.focus()
    page.keyboard.press("Enter")

    missing = count(answers, "Governing Law", uncertain=False)
    expect(page.get_by_text(f"{missing} of 816 answers")).to_be_visible()
    expect(page.get_by_role("gridcell", name="No clause found").first).to_be_visible()
    expect(page.locator("#review")).to_be_focused()

    # The reset of the decisions, the filters for the clause, the contract and the result, then the
    # button.
    for key in ("Tab", "Tab", "Tab", "Tab", "Tab", "Enter"):
        page.keyboard.press(key)
    expect(page.get_by_text("816 answers", exact=True)).to_be_visible()
    expect(page.locator("#result-filter")).to_contain_text("All results")


def test_keyboard_leads_from_the_filter_over_the_list_to_the_passage(
    browser: Browser, url: str, answers: dict[str, Answer]
) -> None:
    page = open_review(browser, url)
    lowest_first = sorted(
        (answer for answer in answers.values() if answer.clause_type == "Governing Law"),
        key=lambda answer: answer.confidence,
    )
    second = lowest_first[1]
    assert second.passage is not None

    page.locator("#clause-type-filter").focus()
    page.keyboard.press("Enter")
    # Keys that come before the choices are open get lost, so wait as a person would.
    expect(page.get_by_placeholder("Search")).to_be_focused()
    page.keyboard.type("Governing")
    expect(page.get_by_role("option")).to_have_count(1)
    page.keyboard.press("Enter")
    expect(page.get_by_text("102 of 816 answers")).to_be_visible()

    # Two more filters, the button, the header of the list, its first row.
    for key in ("Tab", "Tab", "Tab", "Tab", "ArrowDown", "ArrowDown", "Space"):
        page.keyboard.press(key)

    expect(page.get_by_role("heading", name="Governing Law")).to_be_visible()
    expect(page.get_by_text(f"{second.contract_title}, confidence")).to_be_visible()
    expect(page.locator("mark")).to_have_text(second.passage.text)
    expect(page.locator("mark")).to_be_in_viewport()
    # The buttons to accept, to reject and to go on, the switch, then the contract.
    for _ in range(5):
        page.keyboard.press("Tab")
    expect(page.get_by_role("region", name=second.contract_title)).to_be_focused()


def test_wrong_answers_from_the_overview_show_what_the_experts_marked(
    browser: Browser, url: str, answers: dict[str, Answer], outcomes: dict[Question, Outcome]
) -> None:
    page = open_overview(browser, url)
    wrong = [a for a in answers.values() if outcomes[question_of(a)] is Outcome.WRONG_PASSAGE]
    lowest = min(wrong, key=lambda answer: answer.confidence)
    assert lowest.passage is not None

    page.get_by_role("link", name="marked the wrong passage").click()
    expect(page.get_by_text(f"{len(wrong)} of 816 answers")).to_be_visible()
    expect(page.locator("#result-filter")).to_contain_text("Wrong: other passage")
    page.get_by_role("gridcell", name=lowest.clause_type).first.click()

    expect_shown(page, lowest)
    expect(page.get_by_text("Wrong: ").last).to_be_visible()
    expect(page.locator("mark.model")).to_have_text(lowest.passage.text)
    expect(page.locator("mark.model")).to_be_in_viewport()
    page.get_by_role("button", name="Experts'").click()
    expect(page.locator("mark.experts").first).to_be_in_viewport()
    expect(page.locator("mark.experts").first).to_be_focused()

    # It stays off for the next answers too.
    page.get_by_role("switch", name="Compare with the experts").click()
    expect(page.locator("mark.experts")).to_have_count(0)
    page.get_by_role("button", name="Next").click()
    expect(page.locator("#passage-detail")).not_to_contain_text(lowest.contract_title)
    expect(page.locator("mark")).to_have_count(1)
    expect(page.locator(".contract-viewer-label")).to_have_count(0)


def test_keyboard_compares_a_missed_clause_with_the_experts(
    browser: Browser, url: str, answers: dict[str, Answer], outcomes: dict[Question, Outcome]
) -> None:
    missed = next(a for a in answers.values() if outcomes[question_of(a)] is Outcome.MISSED_CLAUSE)
    page = browser.new_page(viewport={"width": 1280, "height": 800})
    page.goto(f"{url}/review?clause={missed.clause_type}&contract={missed.contract_id}")
    expect_shown(page, missed)
    expect(page.get_by_text("The model marked no passage in this contract.")).to_be_visible()
    expect(page.locator("mark")).to_have_count(0)

    page.get_by_role("switch", name="Compare with the experts").focus()
    page.keyboard.press("Space")

    expect(page.get_by_text("Wrong: the model found nothing, but the experts")).to_be_visible()
    expect(page.locator("mark.experts").first).to_be_in_viewport()
    for key in ("Tab", "Enter"):
        page.keyboard.press(key)
    expect(page.locator("mark.experts").first).to_be_focused()
    # The keys of the decision work from there too.
    page.keyboard.press("r")
    expect(page.get_by_text("Your decision: Rejected")).to_be_visible()


def test_small_screen_has_no_sideways_scrolling_and_says_when_no_clause_was_found(
    browser: Browser, url: str
) -> None:
    overview = open_overview(browser, url, width=375)
    assert overview.evaluate("document.documentElement.scrollWidth") == 375
    page = open_review(browser, url, width=375)

    page.get_by_role("gridcell", name="No clause found").first.click()

    expect(page.get_by_text("The model marked no passage in this contract.")).to_be_visible()
    expect(page.locator("mark")).to_have_count(0)
    page.get_by_role("button", name="Accept").click()
    expect(page.get_by_text("Your decision: Accepted")).to_be_visible()
    page.get_by_role("switch", name="Compare with the experts").click()
    expect(page.locator(".contract-viewer-verdict")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") == 375


@pytest.mark.parametrize("width", [375, 320])
def test_no_text_of_a_chart_is_cut_off_or_covered_on_a_phone(
    browser: Browser, url: str, width: int
) -> None:
    page = open_overview(browser, url, width)

    charts = ("#attention-chart", "#calibration-chart", "#confidence-chart", ".planner-chart > div")
    for name in charts:
        chart = page.locator(name)
        frame = chart.bounding_box()
        names = chart.locator(".annotation, .xtick text, .xtitle")
        texts = [text.bounding_box() for text in names.all()]
        boxes = [box for box in texts if box]
        assert frame
        assert boxes
        for box in boxes:
            assert frame["x"] - 1 <= box["x"]
            assert box["x"] + box["width"] <= frame["x"] + frame["width"] + 1
        for one, other in combinations(boxes, 2):
            assert not overlap(one, other)


def overlap(one: FloatRect, other: FloatRect) -> bool:
    across = min(one["x"] + one["width"], other["x"] + other["width"]) - max(one["x"], other["x"])
    down = min(one["y"] + one["height"], other["y"] + other["height"]) - max(one["y"], other["y"])
    return across > 1 and down > 1


def test_wide_screen_shows_the_list_and_the_contract_side_by_side_to_the_bottom(
    browser: Browser, url: str
) -> None:
    page = open_review(browser, url)
    page.get_by_role("gridcell").first.click()
    expect(page.locator("mark, .contract-viewer-message").first).to_be_visible()

    answers, passage = (page.locator(name).bounding_box() for name in (".answers", ".passage"))

    assert answers is not None
    assert passage is not None
    assert answers["x"] + answers["width"] < passage["x"]
    assert (answers["y"], answers["height"]) == (passage["y"], passage["height"])
    assert 760 < passage["y"] + passage["height"] <= 800


def test_page_starts_in_the_mode_of_the_system_and_follows_it(browser: Browser, url: str) -> None:
    page = open_overview(browser, url, mode="dark")
    # The first trace is the track.
    bar = page.locator("#attention-chart .trace.bars").nth(1).locator("path").first
    switch = page.get_by_role("switch", name="Dark mode")
    expect(switch).to_be_checked()
    expect(page.locator("body")).to_have_css("background-color", rgb(page_colours("dark")["page"]))
    expect(bar).to_have_css("fill", rgb(DARK["not-found"]))

    page.emulate_media(color_scheme="light")

    expect(switch).not_to_be_checked()
    expect(page.locator("body")).to_have_css("background-color", rgb(page_colours("light")["page"]))
    expect(bar).to_have_css("fill", rgb(LIGHT["not-found"]))


def test_chosen_mode_stays_after_a_reload_and_is_there_before_the_page_is_drawn(
    browser: Browser, url: str
) -> None:
    page = open_review(browser, url)
    page.add_init_script(
        "new MutationObserver(() => { if (document.body) "
        "window.firstMode ??= document.documentElement.dataset.mode ?? 'none'; })"
        ".observe(document, {childList: true, subtree: true})"
    )
    switch = page.get_by_role("switch", name="Dark mode")
    switch.focus()
    page.keyboard.press("Space")
    expect(switch).to_be_checked()

    page.reload()

    expect(switch).to_be_checked()
    assert page.evaluate("window.firstMode") == "dark"
    # The choice counts more than the system.
    page.emulate_media(color_scheme="dark")
    page.emulate_media(color_scheme="light")
    expect(switch).to_be_checked()


def rgb(colour: str) -> str:
    """Return a colour as the browser writes it."""
    return f"rgb({', '.join(str(channel) for channel in bytes.fromhex(colour[1:]))})"


@pytest.mark.parametrize("mode", ["light", "dark"])
@pytest.mark.parametrize("width", [1280, 375])
def test_pages_pass_an_automated_accessibility_check(
    browser: Browser, url: str, width: int, mode: Mode
) -> None:
    overview = open_overview(browser, url, width, mode)
    for table in overview.get_by_text("Show as a table").all():
        table.click()
    assert accessibility_problems(overview) == []

    review = open_review(browser, url, width, mode)
    review.get_by_role("gridcell").first.click()
    expect(review.locator("mark, .contract-viewer-message").first).to_be_visible()
    review.get_by_role("button", name="Accept").click()
    expect(review.get_by_text("Your decision: Accepted")).to_be_visible()
    assert accessibility_problems(review) == []
    review.goto(f"{url}/review?result=wrong-passage")
    review.get_by_role("gridcell").first.click()
    expect(review.locator("mark.experts").first).to_be_visible()
    assert accessibility_problems(review) == []


def accessibility_problems(page: Page) -> list[str]:
    """Return what axe-core finds against WCAG 2.2 A and AA, and against its best practices."""
    rules = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]
    result = Axe().run(
        page,
        # Dash hides this field in each dropdown from screen readers, although it can have the
        # focus. It passes the focus on to the button at once, so nobody gets stuck there.
        context={"exclude": [[".dash-dropdown-focus-target"]]},
        options={"runOnly": {"type": "tag", "values": rules}},
    )
    # An empty result must mean "no problems" and not "nothing was checked".
    assert len(result.response["passes"]) > 20
    return [
        f"{problem['id']}: {node['html']}"
        for problem in result.response["violations"]
        for node in problem["nodes"]
    ]


class Requests:
    """Everything that the page sends, as one text per request."""

    def __init__(self, page: Page) -> None:
        self.sent: list[str] = []
        page.on("request", self._remember)
        page.on("websocket", lambda socket: self.sent.append(f"websocket {socket.url}"))

    def _remember(self, request: Request) -> None:
        # Headers too, because a cookie would be one.
        self.sent.append(f"{request.url} {request.headers} {request.post_data}")


def test_keyboard_alone_decides_goes_on_reloads_and_resets_without_telling_the_server(
    browser: Browser, url: str, answers: dict[str, Answer]
) -> None:
    page = open_review(browser, url)
    requests = Requests(page)
    first, second, third, *_ = sorted(answers.values(), key=lambda answer: answer.confidence)
    decision = page.locator("#decision-bar p").first
    announced = page.locator("#decision-bar").get_by_role("status")
    rows = page.locator("#answer-list .ag-center-cols-container").get_by_role("row")

    # The button that clears the filters, the header of the list, its first row.
    page.locator("#result-filter").focus()
    for key in ("Tab", "Tab", "ArrowDown", "Space"):
        page.keyboard.press(key)
    expect_shown(page, first)
    requests.sent.clear()

    page.keyboard.press("a")
    expect(decision).to_have_text("Your decision: Accepted")
    expect(announced).to_have_text("Accepted.")
    expect(rows.nth(0)).to_contain_text("Accepted")
    page.keyboard.press("r")
    expect(decision).to_have_text("Your decision: Rejected")
    page.keyboard.press("r")
    expect(decision).to_have_text("Your decision: none yet")
    page.keyboard.press("a")
    expect(page.get_by_text("1 of 816 decided")).to_be_visible()
    assert requests.sent == []

    page.keyboard.press("n")
    expect_shown(page, second)
    expect(announced).to_have_text("")
    expect(rows.nth(1).get_by_role("gridcell").first).to_be_focused()
    page.keyboard.press("r")
    expect(rows.nth(1)).to_contain_text("Rejected")

    # "Next" skips both decided answers, also after a reload.
    page.reload()
    expect(rows.nth(0)).to_contain_text("Accepted")
    expect(rows.nth(1)).to_contain_text("Rejected")
    expect(page.get_by_text("2 of 816 decided: 1 accepted, 1 rejected")).to_be_visible()
    page.locator("#result-filter").focus()
    for key in ("Tab", "Tab", "ArrowDown", "Space"):
        page.keyboard.press(key)
    expect_shown(page, first)
    page.keyboard.press("n")
    expect_shown(page, third)

    requests.sent.clear()
    reset = page.get_by_role("button", name="Reset decisions")
    # Back over the filters and their button.
    for _ in range(6):
        if not reset.evaluate("button => button === document.activeElement"):
            page.keyboard.press("Shift+Tab")
    expect(reset).to_be_focused()
    page.once("dialog", lambda dialog: dialog.dismiss())
    page.keyboard.press("Enter")
    expect(page.get_by_text("2 of 816 decided")).to_be_visible()
    page.once("dialog", lambda dialog: dialog.accept())
    page.keyboard.press("Enter")
    expect(page.get_by_text("0 of 816 decided")).to_be_visible()
    expect(rows.nth(0)).not_to_contain_text("Accepted")
    assert requests.sent == []

    page.reload()
    expect(page.get_by_text("0 of 816 decided")).to_be_visible()
    assert requests.sent
    assert_no_decision_in(requests)
    assert page.context.cookies() == []


def test_server_never_gets_a_decision_with_the_selected_answer(
    browser: Browser, url: str, answers: dict[str, Answer]
) -> None:
    page = open_review(browser, url)
    requests = Requests(page)
    first, second, *_ = sorted(answers.values(), key=lambda answer: answer.confidence)
    page.get_by_role("gridcell").first.click()
    expect_shown(page, first)
    page.keyboard.press("a")
    page.keyboard.press("n")
    expect_shown(page, second)

    # Back to the decided answer, which sends its whole row.
    page.keyboard.press("ArrowUp")
    page.keyboard.press("Space")
    expect_shown(page, first)

    # The decision does not depend on the page, and the keys also work after a click on the panel.
    page.get_by_role("link", name="Overview").click()
    expect(page.locator("#review")).to_be_hidden()
    page.get_by_role("link", name="Review").click()
    expect(page.get_by_text("Your decision: Accepted")).to_be_visible()
    page.locator("#passage-heading").click()
    page.keyboard.press("r")
    expect(page.get_by_text("Your decision: Rejected")).to_be_visible()

    assert any(f'"answer_id":"{first.answer_id}"' in request for request in requests.sent)
    assert_no_decision_in(requests)


def test_next_follows_the_filter_and_typing_in_a_filter_decides_nothing(
    browser: Browser, url: str, answers: dict[str, Answer]
) -> None:
    page = open_review(browser, url)
    page.get_by_role("gridcell").first.click()
    expect(page.locator("mark, .contract-viewer-message").first).to_be_visible()

    page.locator("#clause-type-filter").click()
    expect(page.get_by_placeholder("Search")).to_be_focused()
    # Has all three keys.
    page.keyboard.type("change of control")
    expect(page.get_by_role("option")).to_have_count(1)
    page.keyboard.press("Enter")
    expect(page.get_by_text("102 of 816 answers")).to_be_visible()
    expect(page.get_by_text("0 of 816 decided")).to_be_visible()

    page.get_by_role("button", name="Next").click()

    first = min(
        (answer for answer in answers.values() if answer.clause_type == "Change Of Control"),
        key=lambda answer: answer.confidence,
    )
    expect_shown(page, first)
    expect(page.locator("#decision-bar").get_by_role("status")).to_contain_text(
        f"Change Of Control, {first.contract_title}"
    )


@pytest.mark.parametrize(
    ("script", "message"),
    [
        (
            "Object.defineProperty(window, 'localStorage', "
            "{get() { throw new DOMException('Blocked', 'SecurityError'); }})",
            "They last until you close or reload the page.",
        ),
        (
            "localStorage.setItem('clause-review.decisions', '{\"version\": 0, \"old\": []}')",
            "The decisions saved in this browser cannot be read.",
        ),
    ],
    ids=["blocked", "damaged"],
)
def test_page_works_without_usable_storage_and_says_so(
    browser: Browser, url: str, script: str, message: str
) -> None:
    page = browser.new_page()
    page.add_init_script(script)
    page.goto(f"{url}/review")
    expect(page.get_by_text(message)).to_be_visible()

    page.get_by_role("gridcell").first.click()
    expect(page.locator("mark, .contract-viewer-message").first).to_be_visible()
    page.keyboard.press("a")

    expect(page.get_by_text("1 of 816 decided")).to_be_visible()
    page.get_by_role("switch", name="Dark mode").click()
    expect(page.locator("html")).to_have_attribute("data-mode", "dark")


def expect_shown(page: Page, answer: Answer) -> None:
    """Wait until the panel shows this answer."""
    expect(page.locator("#passage-heading")).to_have_text(answer.clause_type)
    expect(page.locator("#passage-detail")).to_contain_text(f"{answer.contract_title}, confidence")


def assert_no_decision_in(requests: Requests) -> None:
    sent = "\n".join(requests.sent).lower()
    assert "accepted" not in sent
    assert "rejected" not in sent
