from collections.abc import Iterator
import json

import httpx2
from playwright.sync_api import Browser, Page, Response, WebSocket, expect
import pytest
from websockets.sync.client import connect


def set_statuses(ip: str, statuses: list[str]) -> None:
    httpx2.post(f"http://{ip}:3080/control/statuses", json=statuses).raise_for_status()


@pytest.fixture(autouse=True)
def reset() -> Iterator[None]:
    set_statuses("172.30.0.11", [])
    set_statuses("172.30.0.12", [])
    with connect("ws://frontend/rpc") as socket:
        for id, ip in [(1, "172.30.0.11"), (2, "172.30.0.12")]:
            socket.send(json.dumps({"jsonrpc": "2.0", "method": "rename_vm", "params": {"id": id, "title": ip}}))
    yield


def open_page(page: Page) -> None:
    page.goto("/")
    expect(page.get_by_role("tab")).to_have_text(["172.30.0.11", "172.30.0.12"])


def rename_first_tab(page: Page, title: str) -> None:
    page.get_by_role("tab").first.click(button="right")
    page.get_by_role("menuitem", name="Rename").click()
    expect(page.get_by_role("textbox")).to_be_focused()
    page.get_by_role("textbox").fill(title)


def test_page_load_shows_one_tab_per_vm_and_the_first_is_current(page: Page) -> None:
    open_page(page)

    expect(page.get_by_role("tab").first).to_have_attribute("aria-selected", "true")
    expect(page.locator("iframe")).to_have_attribute("src", "http://172.30.0.11:3080/workspace")


def test_click_switches_the_current_tab_and_iframe(page: Page) -> None:
    open_page(page)

    page.get_by_role("tab").nth(1).click()

    expect(page.get_by_role("tab").nth(1)).to_have_attribute("aria-selected", "true")
    expect(page.get_by_role("tab").first).to_have_attribute("aria-selected", "false")
    expect(page.locator("iframe:visible")).to_have_attribute("src", "http://172.30.0.12:3080/workspace")
    expect(page.frame_locator("iframe:visible").locator("h1")).to_have_text("codeg workspace 172.30.0.12")


def test_iframe_keeps_its_state_across_tab_switches(page: Page) -> None:
    open_page(page)
    page.frame_locator("iframe").locator("#scratch").fill("draft")

    page.get_by_role("tab").nth(1).click()
    page.get_by_role("tab").first.click()

    expect(page.frame_locator("iframe:visible").locator("#scratch")).to_have_value("draft")


def test_indicator_follows_busy_state(page: Page) -> None:
    open_page(page)
    first = page.get_by_role("tab").first
    expect(first.get_by_label("Idle")).to_be_visible()

    set_statuses("172.30.0.11", ["in_progress", "pending_review"])
    expect(first.get_by_label("Busy")).to_be_visible(timeout=5000)
    expect(page.get_by_role("tab").nth(1).get_by_label("Idle")).to_be_visible()

    set_statuses("172.30.0.11", ["pending_review", "completed", "cancelled"])
    expect(first.get_by_label("Idle")).to_be_visible(timeout=5000)


def test_rename_through_the_context_menu_persists(page: Page) -> None:
    open_page(page)

    rename_first_tab(page, "build box")
    page.keyboard.press("Enter")

    expect(page.get_by_role("tab")).to_have_text(["build box", "172.30.0.12"])
    page.reload()
    expect(page.get_by_role("tab")).to_have_text(["build box", "172.30.0.12"])


def test_rename_reaches_another_browser(page: Page, browser: Browser) -> None:
    other = browser.new_context().new_page()
    other.goto("http://frontend/")
    open_page(page)

    rename_first_tab(page, "build box")
    page.get_by_role("tab", name="172.30.0.12").click()

    expect(other.get_by_role("tab")).to_have_text(["build box", "172.30.0.12"])


def test_codeg_secret_never_reaches_the_browser(page: Page) -> None:
    received: list[str] = []

    def record_response(response: Response) -> None:
        if response.url.startswith("http://frontend/"):
            received.append(response.text())

    def record_frames(socket: WebSocket) -> None:
        socket.on("framereceived", lambda frame: received.append(str(frame)))

    page.on("response", record_response)
    page.on("websocket", record_frames)
    open_page(page)
    set_statuses("172.30.0.11", ["in_progress"])
    expect(page.get_by_role("tab").first.get_by_label("Busy")).to_be_visible(timeout=5000)

    assert received
    assert not [text for text in received if "e2e-secret" in text]
