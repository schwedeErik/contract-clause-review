"""Follows the path from the list to the marked passage in a real browser."""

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


def open_page(browser: Browser, url: str, width: int, height: int) -> Page:
    page = browser.new_page(viewport={"width": width, "height": height})
    page.goto(url)
    expect(page.locator(".js-plotly-plot .points").first).to_be_visible()
    expect(page.get_by_role("gridcell").first).to_be_visible()
    return page


def test_keyboard_leads_from_the_filter_over_the_list_to_the_passage(
    browser: Browser, url: str, answers: dict[str, Answer]
) -> None:
    page = open_page(browser, url, 1280, 800)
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

    # The contract filter, the header of the list, its first row.
    for key in ("Tab", "Tab", "ArrowDown", "ArrowDown", "Space"):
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
    page = open_page(browser, url, 375, 812)

    page.get_by_role("gridcell", name="No clause found").first.click()

    expect(page.get_by_text("The model marked no passage in this contract.")).to_be_visible()
    expect(page.locator("mark")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth") == 375
