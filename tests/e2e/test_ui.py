from collections.abc import Iterator
import json
import re
from typing import Any

import httpx2
from playwright.sync_api import Browser, Dialog, Locator, Page, Response, WebSocket, expect
import pytest
from websockets.sync.client import connect


def set_statuses(ip: str, statuses: list[str]) -> None:
    httpx2.post(f"http://{ip}:3080/control/statuses", json=statuses).raise_for_status()


def set_daemon(mount_error: str | None) -> None:
    state: dict[str, Any] = {"mounts": [], "mount_error": mount_error}
    httpx2.post("http://vm-herd-fs:8742/control/state", json=state).raise_for_status()


def daemon_requests() -> list[dict[str, Any]]:
    requests: list[dict[str, Any]] = httpx2.get("http://vm-herd-fs:8742/control/requests").json()
    return requests


def ensure_vm(organization_id: int, name: str) -> None:
    with connect("ws://frontend/rpc") as socket:
        params = {"organization_id": organization_id, "name": name}
        socket.send(json.dumps({"jsonrpc": "2.0", "method": "create_vm", "params": params, "id": 1}))
        while "id" not in json.loads(socket.recv()):
            pass


@pytest.fixture(autouse=True)
def reset() -> Iterator[None]:
    set_statuses("172.30.0.11", [])
    set_statuses("172.30.0.12", [])
    set_statuses("172.30.0.13", [])
    set_daemon(None)
    with connect("ws://frontend/rpc") as socket:
        for id, ip in [(1, "172.30.0.11"), (2, "172.30.0.12"), (3, "172.30.0.13")]:
            socket.send(json.dumps({"jsonrpc": "2.0", "method": "rename_vm", "params": {"id": id, "title": ip}}))
    yield


def organization_tabs(page: Page) -> Locator:
    return page.get_by_role("tablist").first.get_by_role("tab")


def vm_tabs(page: Page) -> Locator:
    return page.get_by_role("tablist").last.get_by_role("tab")


def open_page(page: Page) -> None:
    page.goto("/")
    expect(vm_tabs(page)).to_have_text(["172.30.0.11", "172.30.0.12"])


def open_add_dialog(page: Page) -> Locator:
    page.get_by_role("button", name="Add VM").click()
    return page.get_by_role("textbox", name="Name")


def rename_first_tab(page: Page, title: str) -> None:
    vm_tabs(page).first.click(button="right")
    page.get_by_role("menuitem", name="Rename").click()
    expect(page.get_by_role("textbox")).to_be_focused()
    page.get_by_role("textbox").fill(title)


def test_page_load_shows_one_tab_per_vm_and_the_first_is_current(page: Page) -> None:
    open_page(page)

    expect(vm_tabs(page).first).to_have_attribute("aria-selected", "true")
    expect(page.locator("iframe")).to_have_attribute("src", "http://172.30.0.11:3080/workspace")


def test_click_switches_the_current_tab_and_iframe(page: Page) -> None:
    open_page(page)

    vm_tabs(page).nth(1).click()

    expect(vm_tabs(page).nth(1)).to_have_attribute("aria-selected", "true")
    expect(vm_tabs(page).first).to_have_attribute("aria-selected", "false")
    expect(page.locator("iframe:visible")).to_have_attribute("src", "http://172.30.0.12:3080/workspace")
    expect(page.frame_locator("iframe:visible").locator("h1")).to_have_text("codeg workspace 172.30.0.12")


def test_iframe_keeps_its_state_across_tab_switches(page: Page) -> None:
    open_page(page)
    page.frame_locator("iframe").locator("#scratch").fill("draft")

    vm_tabs(page).nth(1).click()
    vm_tabs(page).first.click()

    expect(page.frame_locator("iframe:visible").locator("#scratch")).to_have_value("draft")


def test_indicator_follows_busy_state(page: Page) -> None:
    open_page(page)
    first = vm_tabs(page).first
    expect(first.get_by_label("Idle")).to_be_visible()

    set_statuses("172.30.0.11", ["in_progress", "pending_review"])
    expect(first.get_by_label("Busy")).to_be_visible(timeout=5000)
    expect(vm_tabs(page).nth(1).get_by_label("Idle")).to_be_visible()

    set_statuses("172.30.0.11", ["pending_review", "completed", "cancelled"])
    expect(first.get_by_label("Idle")).to_be_visible(timeout=5000)


def test_rename_through_the_context_menu_persists(page: Page) -> None:
    open_page(page)

    rename_first_tab(page, "build box")
    page.keyboard.press("Enter")

    expect(vm_tabs(page)).to_have_text(["build box", "172.30.0.12"])
    page.reload()
    expect(vm_tabs(page)).to_have_text(["build box", "172.30.0.12"])


def test_rename_reaches_another_browser(page: Page, browser: Browser) -> None:
    other = browser.new_context().new_page()
    other.goto("http://frontend/")
    open_page(page)

    rename_first_tab(page, "build box")
    vm_tabs(page).filter(has_text="172.30.0.12").click()

    expect(vm_tabs(other)).to_have_text(["build box", "172.30.0.12"])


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
    expect(vm_tabs(page).first.get_by_label("Busy")).to_be_visible(timeout=5000)

    assert received
    assert not [text for text in received if "e2e-secret" in text]


def test_organization_selection_shows_only_its_vms(page: Page) -> None:
    open_page(page)
    expect(organization_tabs(page)).to_have_text(["One", "Two", "Three", "Four", "Five"])
    expect(organization_tabs(page).first).to_have_attribute("aria-selected", "true")

    organization_tabs(page).nth(1).click()

    expect(vm_tabs(page)).to_have_text(["172.30.0.13"])
    expect(page.locator("iframe:visible")).to_have_attribute("src", "http://172.30.0.13:3080/workspace")


def test_organization_without_vms_shows_no_tabs_and_no_iframe(page: Page) -> None:
    open_page(page)

    organization_tabs(page).nth(2).click()

    expect(vm_tabs(page)).to_have_count(0)
    expect(page.locator("iframe:visible")).to_have_count(0)


def test_organization_indicator_follows_its_vms(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(1).click()
    expect(organization_tabs(page).first.get_by_label("Idle")).to_be_visible()

    set_statuses("172.30.0.12", ["in_progress"])

    expect(organization_tabs(page).first.get_by_label("Busy")).to_be_visible(timeout=5000)
    expect(organization_tabs(page).nth(1).get_by_label("Idle")).to_be_visible()


def test_return_to_an_organization_keeps_its_current_vm_and_iframe(page: Page) -> None:
    open_page(page)
    vm_tabs(page).nth(1).click()
    page.frame_locator("iframe:visible").locator("#scratch").fill("draft")

    organization_tabs(page).nth(1).click()
    organization_tabs(page).first.click()

    expect(vm_tabs(page).nth(1)).to_have_attribute("aria-selected", "true")
    expect(page.frame_locator("iframe:visible").locator("#scratch")).to_have_value("draft")


def test_add_vm_dialog_prefills_a_generated_name_in_a_cattle_organization(page: Page) -> None:
    open_page(page)

    name = open_add_dialog(page)

    expect(name).to_be_focused()
    expect(name).to_have_value(re.compile(r"^[a-z]+-[a-z]+$"))


def test_add_vm_dialog_is_empty_in_a_pet_organization(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(1).click()

    expect(open_add_dialog(page)).to_have_value("")


def test_create_adds_a_current_tab_without_iframe_and_sends_no_mount(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(3).click()

    open_add_dialog(page).fill("suspicious-cartwright")
    page.keyboard.press("Enter")

    expect(page.get_by_role("dialog")).to_have_count(0)
    created = vm_tabs(page).filter(has_text="suspicious-cartwright")
    expect(created).to_have_attribute("aria-selected", "true")
    expect(page.locator("iframe:visible")).to_have_count(0)
    assert daemon_requests() == []


def test_duplicate_name_keeps_the_dialog_open_with_a_message(page: Page) -> None:
    ensure_vm(4, "twice")
    open_page(page)
    organization_tabs(page).nth(3).click()
    count = vm_tabs(page).count()

    open_add_dialog(page).fill("twice")
    page.keyboard.press("Enter")

    expect(page.get_by_role("alert")).to_contain_text("twice")
    expect(page.get_by_role("dialog")).to_be_visible()
    page.keyboard.press("Escape")
    expect(vm_tabs(page)).to_have_count(count)


def test_new_vm_reaches_another_browser(page: Page, browser: Browser) -> None:
    other = browser.new_context().new_page()
    other.goto("http://frontend/")
    organization_tabs(other).nth(3).click()
    open_page(page)
    organization_tabs(page).nth(3).click()

    open_add_dialog(page).fill("shared-box")
    page.keyboard.press("Enter")

    expect(vm_tabs(other).filter(has_text="shared-box")).to_have_count(1)


def test_pet_creation_mounts_the_vm_directory_at_dst_with_the_name(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(4).click()

    open_add_dialog(page).fill("workstation")
    page.keyboard.press("Enter")

    expect(page.get_by_role("dialog")).to_have_count(0)
    assert [request["params"] for request in daemon_requests() if request["method"] == "mount"] == [
        {"type": "pet", "src": "/data/workdir/five/workstation", "dst": "/dev/five/workstation"}
    ]


def test_mount_from_the_menu_moves_the_storage_icon(page: Page) -> None:
    open_page(page)

    vm_tabs(page).first.click(button="right")
    page.get_by_role("menuitem", name="Mount").click()

    expect(vm_tabs(page).first.get_by_label("Mounted")).to_be_visible()
    assert [request["params"] for request in daemon_requests()] == [
        {"type": "cattle", "src": "/data/workdir/one/172.30.0.11", "dst": "/dev/one"}
    ]

    vm_tabs(page).nth(1).click(button="right")
    page.get_by_role("menuitem", name="Mount").click()

    expect(vm_tabs(page).nth(1).get_by_label("Mounted")).to_be_visible()
    expect(vm_tabs(page).first.get_by_label("Mounted")).to_have_count(0)


def test_mount_error_shows_an_alert(page: Page) -> None:
    set_daemon("foreign mount at /dev/one")
    messages: list[str] = []

    def record_alert(dialog: Dialog) -> None:
        messages.append(dialog.message)
        dialog.accept()

    page.on("dialog", record_alert)
    open_page(page)

    vm_tabs(page).first.click(button="right")
    page.get_by_role("menuitem", name="Mount").click()

    expect(page.get_by_role("menuitem", name="Mount")).to_have_count(0)
    assert messages == ["foreign mount at /dev/one"]


def test_pet_vm_menu_has_no_mount_item(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(1).click()

    vm_tabs(page).first.click(button="right")

    expect(page.get_by_role("menuitem", name="Rename")).to_be_visible()
    expect(page.get_by_role("menuitem", name="Mount")).to_have_count(0)
