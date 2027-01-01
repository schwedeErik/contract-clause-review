"""Follows the paths from the overview to the list and to the marked passage in a real browser."""

from collections.abc import Iterator
from threading import Thread

import pytest
from playwright.sync_api import Browser, Page, expect, sync_playwright
from werkzeug.serving import make_server

from clause_review.data.parquet_repository import ParquetRepository
from clause_review.domain.answers import Answer
from clause_review.ui.app import create_app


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


def open_overview(browser: Browser, url: str, width: int = 1280) -> Page:
    page = browser.new_page(viewport={"width": width, "height": 800})
    page.goto(url)
    expect(page.locator("#attention-chart .bars").first).to_be_visible()
    expect(page.locator("#confidence-chart .points").first).to_be_visible()
    return page


def open_review(browser: Browser, url: str, width: int = 1280) -> Page:
    page = browser.new_page(viewport={"width": width, "height": 800})
    page.goto(f"{url}/review")
    expect(page.get_by_role("gridcell").first).to_be_visible()
    return page


def count(answers: dict[str, Answer], clause_type: str, uncertain: bool) -> int:
    return sum(
        answer.confidence < 0.5 if uncertain else answer.passage is None
        for answer in answers.values()
        if answer.clause_type == clause_type
    )


def test_a_click_on_a_bar_shows_its_answers(
    browser: Browser, url: str, answers: dict[str, Answer]
) -> None:
    page = open_overview(browser, url)
    # The second group of bars is "Uncertain", and the chart and the table have the same order.
    clause_type = page.locator("tbody th").first.inner_text()
    bar = page.locator("#attention-chart .trace.bars").nth(1).locator(".point path").first
    shown = f"{count(answers, clause_type, uncertain=True)} of 816 answers"

    for _ in range(2):  # The same bar must work again after going back.
        box = bar.bounding_box()
        assert box is not None
        page.mouse.click(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        expect(page.get_by_text(shown)).to_be_visible()
        expect(page.locator("#clause-type-filter")).to_contain_text(clause_type)
        expect(page.locator("#result-filter")).to_contain_text("Uncertain, below 50%")
        expect(page).to_have_title("Review - Contract clause review")
        page.go_back()
        expect(page.locator("#review")).to_be_hidden()
        expect(bar).to_be_visible()


def test_keyboard_sets_a_filter_from_the_overview_and_clears_it(
    browser: Browser, url: str, answers: dict[str, Answer]
) -> None:
    page = open_overview(browser, url)
    row = page.get_by_role("row").filter(has_text="Governing Law")

    row.get_by_role("link").first.focus()
    page.keyboard.press("Enter")

    missing = count(answers, "Governing Law", uncertain=False)
    expect(page.get_by_text(f"{missing} of 816 answers")).to_be_visible()
    expect(page.get_by_role("gridcell", name="No clause found").first).to_be_visible()
    expect(page.locator("#review")).to_be_focused()

    # The filters for the clause, the contract and the result, then the button.
    for key in ("Tab", "Tab", "Tab", "Tab", "Enter"):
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
    page.keyboard.press("Tab")
    expect(page.get_by_role("region", name=second.contract_title)).to_be_focused()


def test_small_screen_has_no_sideways_scrolling_and_says_when_no_clause_was_found(
    browser: Browser, url: str
) -> None:
    overview = open_overview(browser, url, width=375)
    assert overview.evaluate("document.documentElement.scrollWidth") == 375
    page = open_review(browser, url, width=375)

    page.get_by_role("gridcell", name="No clause found").first.click()

    expect(page.get_by_text("The model marked no passage in this contract.")).to_be_visible()
    expect(page.locator("mark")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth") == 375
