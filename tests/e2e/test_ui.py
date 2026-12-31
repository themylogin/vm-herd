from collections.abc import Iterator
import json
import re
import time
from typing import Any, Literal

import httpx2
from playwright.sync_api import Browser, Locator, Page, Request, Response, WebSocket, WebSocketRoute, expect
import pytest
from websockets.sync.client import connect


def set_statuses(ip: str, statuses: list[str]) -> None:
    httpx2.post(f"http://{ip}:3080/control/statuses", json=statuses).raise_for_status()


def set_available(ip: str, available: bool) -> None:
    httpx2.post(f"http://{ip}:3080/control/available", json={"available": available}).raise_for_status()


def set_daemon(mount_error: str | None, mounts: list[dict[str, Any]] | None = None) -> None:
    state: dict[str, Any] = {"mounts": mounts or [], "mount_error": mount_error}
    httpx2.post("http://vm-herd-fs:8742/control/state", json=state).raise_for_status()


def daemon_requests() -> list[dict[str, Any]]:
    requests: list[dict[str, Any]] = httpx2.get("http://vm-herd-fs:8742/control/requests").json()
    return requests


def set_vm_daemon(**state: Any) -> None:
    httpx2.post("http://vm-herd-vm:8743/control/state", json=state).raise_for_status()


def vm_daemon_requests() -> list[dict[str, Any]]:
    requests: list[dict[str, Any]] = httpx2.get("http://vm-herd-vm:8743/control/requests").json()
    return requests


def rpc(method: str, params: dict[str, Any]) -> dict[str, Any]:
    with connect("ws://frontend/rpc") as socket:
        socket.send(json.dumps({"jsonrpc": "2.0", "method": method, "params": params, "id": 1}))
        while "id" not in (message := json.loads(socket.recv())):
            pass
    response: dict[str, Any] = message
    return response


def ensure_vm(organization_id: int, name: str) -> None:
    params = {"template": "Four", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}
    created = rpc("create_vm", {"organization_id": organization_id, "name": name, **params})
    if "result" in created:
        rpc("stop_vm", {"id": created["result"]["id"]})


STOPPED_ELEVEN = [
    {"name": "one-172.30.0.11", "state": "poweroff", "mac": "08:00:27:00:00:11"},
    {"name": "one-172.30.0.12", "state": "running", "mac": "08:00:27:00:00:12"},
    {"name": "two-172.30.0.13", "state": "running", "mac": "08:00:27:00:00:13"},
]


@pytest.fixture(autouse=True)
def reset() -> Iterator[None]:
    set_statuses("172.30.0.11", [])
    set_statuses("172.30.0.12", [])
    set_statuses("172.30.0.13", [])
    set_statuses("control-codeg", [])
    set_available("172.30.0.13", True)
    set_daemon(None)
    set_vm_daemon()
    rpc("refresh_vms", {})
    with connect("ws://frontend/rpc") as socket:
        for id, ip in [(1, "172.30.0.11"), (2, "172.30.0.12")]:
            socket.send(json.dumps({"jsonrpc": "2.0", "method": "rename_vm", "params": {"id": id, "title": ip}}))
    rpc("reorder_organizations", {"ids": [1, 2, 3, 4, 5]})
    one = sorted(vm["id"] for vm in rpc("list_vms", {})["result"] if vm["organization_id"] == 1)
    rpc("reorder_vms", {"organization_id": 1, "ids": one})
    rpc("activate_organization", {"id": 1})
    first_vms: dict[int, int] = {}
    for vm in rpc("list_vms", {})["result"]:
        first_vms.setdefault(vm["organization_id"], vm["id"])
    for id in first_vms.values():
        rpc("activate_vm", {"id": id})
    yield


def organization_tabs(page: Page) -> Locator:
    return page.get_by_role("tablist").first.get_by_role("tab").filter(has_not_text="Control")


def vm_tabs(page: Page) -> Locator:
    return page.get_by_role("tablist").last.get_by_role("tab")


def open_page(page: Page) -> None:
    page.goto("/")
    expect(vm_tabs(page)).to_have_text(["172.30.0.11", "172.30.0.12"])


def open_add_dialog(page: Page) -> Locator:
    page.get_by_role("button", name="Add VM").click()
    return page.get_by_role("textbox", name="Name")


def field(page: Page, label: str) -> Locator:
    return page.get_by_role("spinbutton", name=label)


def choose_menu_item(tab: Locator, page: Page, item: str) -> None:
    tab.click(button="right")
    page.get_by_role("menuitem", name=item).click()


def rename_first_tab(page: Page, title: str) -> None:
    vm_tabs(page).first.click(button="right")
    page.get_by_role("menuitem", name="Rename").click()
    expect(page.get_by_role("textbox")).to_be_focused()
    page.get_by_role("textbox").fill(title)


def test_page_load_shows_one_tab_per_vm_and_the_first_is_current(page: Page) -> None:
    open_page(page)

    expect(vm_tabs(page).first).to_have_attribute("aria-selected", "true")
    expect(page.locator("iframe")).to_have_attribute("src", "http://172.30.0.11:3081/workspace")


def test_click_switches_the_current_tab_and_iframe(page: Page) -> None:
    open_page(page)

    vm_tabs(page).nth(1).click()

    expect(vm_tabs(page).nth(1)).to_have_attribute("aria-selected", "true")
    expect(vm_tabs(page).first).to_have_attribute("aria-selected", "false")
    expect(page.locator("iframe:visible")).to_have_attribute("src", "http://172.30.0.12:3081/workspace")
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


def test_double_click_renames_a_tab(page: Page) -> None:
    open_page(page)

    vm_tabs(page).first.dblclick()
    expect(page.get_by_role("textbox")).to_be_focused()
    page.get_by_role("textbox").fill("build box")
    page.keyboard.press("Enter")

    expect(vm_tabs(page)).to_have_text(["build box", "172.30.0.12"])
    page.reload()
    expect(vm_tabs(page)).to_have_text(["build box", "172.30.0.12"])


def test_double_click_on_a_pet_tab_changes_nothing(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(1).click()

    vm_tabs(page).first.dblclick()

    expect(page.get_by_role("textbox")).to_have_count(0)
    expect(vm_tabs(page)).to_have_text(["172.30.0.13"])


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
    expect(page.locator("iframe:visible")).to_have_attribute("src", "http://172.30.0.13:3081/workspace")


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
    assert [request for request in daemon_requests() if request["method"] == "mount"] == []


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
    open_page(page)
    organization_tabs(other).nth(3).click()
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
        {
            "type": "pet",
            "src": "/data/workdir/five/workstation",
            "dst": "/dev/five/workstation",
            "squash": {"uid": 1000, "gid": 1000},
        }
    ]


def test_mount_from_the_menu_moves_the_storage_icon(page: Page) -> None:
    open_page(page)

    vm_tabs(page).first.click(button="right")
    page.get_by_role("menuitem", name="Mount").click()

    expect(vm_tabs(page).first.get_by_label("Mounted")).to_be_visible()
    assert [request["params"] for request in daemon_requests()] == [
        {
            "type": "cattle",
            "src": "/data/workdir/one/172.30.0.11",
            "dst": "/dev/one",
            "squash": {"uid": 1000, "gid": 1000},
        }
    ]

    expect(vm_tabs(page).first.get_by_label("Mounted")).to_have_class(re.compile("text-orange-500"))
    vm_tabs(page).first.click(button="right")
    mounted = page.get_by_role("menuitem", name="Mounted")
    expect(menu_items(page).first).to_have_text("Mounted")
    expect(page.get_by_role("menuitem", name="Mount", exact=True)).to_have_count(0)
    expect(mounted).to_have_class(re.compile(r"(^| )text-green-600( |$)"))
    green = mounted.evaluate("item => getComputedStyle(item).color")
    mounted.hover()
    expect(mounted).to_have_css("color", green)
    expect(mounted.locator("svg")).to_have_css("color", green)
    mounted.click()
    assert len([request for request in daemon_requests() if request["method"] == "mount"]) == 1

    vm_tabs(page).nth(1).click(button="right")
    page.get_by_role("menuitem", name="Mount").click()

    expect(vm_tabs(page).nth(1).get_by_label("Mounted")).to_be_visible()
    expect(vm_tabs(page).first.get_by_label("Mounted")).to_have_count(0)


def test_mount_in_an_organization_with_overlay_sends_the_overlay(page: Page) -> None:
    ensure_vm(4, "overlay-box")
    open_page(page)
    organization_tabs(page).nth(3).click()

    choose_menu_item(vm_tabs(page).filter(has_text="overlay-box"), page, "Mount")

    expect(vm_tabs(page).filter(has_text="overlay-box").get_by_label("Mounted")).to_be_visible()
    assert [request["params"] for request in daemon_requests() if request["method"] == "mount"] == [
        {
            "type": "cattle",
            "src": "/data/workdir/four/overlay-box",
            "dst": "/dev/four",
            "squash": {"uid": 1000, "gid": 1000},
            "overlay": {"src": "/dev/overlay/four", "directories": [".idea"]},
            "fallback": {"src": "/dev/fallback/four"},
        }
    ]


def error_dialog(page: Page) -> Locator:
    return page.get_by_role("dialog", name="Error")


def close_error_dialog(page: Page, message: str) -> None:
    expect(error_dialog(page)).to_contain_text(message)
    error_dialog(page).get_by_role("button", name="Close").click()
    expect(error_dialog(page)).to_have_count(0)


def test_mount_error_shows_the_error_dialog(page: Page) -> None:
    set_daemon("foreign mount at /dev/one")
    native: list[str] = []
    page.on("dialog", lambda dialog: native.append(dialog.message))
    open_page(page)

    vm_tabs(page).first.click(button="right")
    page.get_by_role("menuitem", name="Mount").click()

    close_error_dialog(page, "foreign mount at /dev/one")
    assert native == []


def test_pet_vm_menu_has_no_mount_or_rename_item(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(1).click()

    vm_tabs(page).first.click(button="right")

    expect(page.get_by_role("menuitem", name="Delete")).to_be_visible()
    expect(page.get_by_role("menuitem", name="Rename")).to_have_count(0)
    expect(page.get_by_role("menuitem", name="Mount")).to_have_count(0)


def test_dialog_fills_the_fields_from_the_first_template_and_refills_on_change(page: Page) -> None:
    open_page(page)

    open_add_dialog(page)

    expect(page.get_by_role("combobox", name="Template")).to_have_text("One-25.04")
    expect(field(page, "CPUs")).to_have_value("2")
    expect(field(page, "Memory (GB)")).to_have_value("4")
    expect(field(page, "Disks")).to_have_value("2")
    expect(field(page, "Disk size (GB)")).to_have_value("8")

    field(page, "CPUs").fill("8")
    page.get_by_role("combobox", name="Template").click()
    page.get_by_role("option", name="One-25.10").click()

    expect(field(page, "CPUs")).to_have_value("4")
    expect(field(page, "Memory (GB)")).to_have_value("6")
    expect(field(page, "Disks")).to_have_value("6")
    expect(field(page, "Disk size (GB)")).to_have_value("16")


def test_create_sends_the_fields_and_starts_the_new_vm(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(3).click()

    open_add_dialog(page).fill("sized-box")
    expect(page.get_by_role("combobox", name="Template")).to_have_text("Four")
    field(page, "CPUs").fill("2")
    field(page, "Memory (GB)").fill("2")
    field(page, "Disks").fill("3")
    field(page, "Disk size (GB)").fill("32")
    page.keyboard.press("Enter")

    expect(page.get_by_role("dialog")).to_have_count(0)
    created = vm_tabs(page).filter(has_text="sized-box")
    expect(created.get_by_label("Waiting")).to_have_class(re.compile("text-purple-600"))
    assert [r["params"] for r in vm_daemon_requests() if r["method"] == "start_vm"] == [{"name": "four-sized-box"}]
    assert [request["params"] for request in vm_daemon_requests() if request["method"] == "create_vm"] == [
        {
            "name": "four-sized-box",
            "template": "Four",
            "os_type": "Debian_64",
            "cpus": 2,
            "memory": 2048,
            "disks": 3,
            "disk_size": 32,
            "bridge_adapter": "enp3s0",
            "efi": True,
        }
    ]


def test_create_in_an_organization_with_a_shared_store_binds_it(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(3).click()

    open_add_dialog(page).fill("bound-box")
    page.keyboard.press("Enter")

    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(vm_tabs(page).filter(has_text="bound-box")).to_have_count(1)
    assert [request["params"] for request in daemon_requests() if request["method"] == "bind"] == [
        {"src": "/dev/shared/four", "dst": "/data/workdir/four/bound-box"}
    ]


def test_machine_creation_error_keeps_the_dialog_open_with_the_message(page: Page) -> None:
    set_vm_daemon(errors={"create_vm": "VBoxManage: error"})
    open_page(page)
    organization_tabs(page).nth(3).click()
    count = vm_tabs(page).count()

    open_add_dialog(page).fill("never-made")
    page.keyboard.press("Enter")

    expect(page.get_by_role("alert")).to_have_text("VBoxManage: error")
    expect(page.get_by_role("dialog")).to_be_visible()
    page.keyboard.press("Escape")
    expect(vm_tabs(page)).to_have_count(count)


def test_start_error_after_creation_keeps_the_dialog_open_and_the_new_tab_stopped(page: Page) -> None:
    set_vm_daemon(errors={"start_vm": "VBoxManage: error"})
    open_page(page)
    organization_tabs(page).nth(3).click()

    open_add_dialog(page).fill("cold-box")
    page.keyboard.press("Enter")

    expect(page.get_by_role("alert")).to_have_text("VBoxManage: error")
    expect(page.get_by_role("dialog")).to_be_visible()
    page.keyboard.press("Escape")
    expect(vm_tabs(page).filter(has_text="cold-box").get_by_label("Stopped")).to_be_visible()


def test_no_matching_template_shows_a_message_and_disables_create(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(2).click()

    open_add_dialog(page)

    expect(page.get_by_role("alert")).to_have_text("No template matches Three")
    expect(page.get_by_role("button", name="Create")).to_be_disabled()


def test_stop_and_start_from_the_menu(page: Page) -> None:
    open_page(page)
    first = vm_tabs(page).first
    expect(first.get_by_label("Idle")).to_be_visible()

    choose_menu_item(first, page, "Stop")

    expect(first.get_by_label("Stopped")).to_be_visible()
    assert [r["params"] for r in vm_daemon_requests() if r["method"] == "stop_vm"] == [{"name": "one-172.30.0.11"}]
    first.click(button="right")
    expect(page.get_by_role("menuitem", name="Start")).to_be_visible()
    expect(page.get_by_role("menuitem", name="Stop")).to_have_count(0)

    page.get_by_role("menuitem", name="Start").click()

    expect(first.get_by_label("Waiting")).to_have_class(re.compile("text-purple-600"))
    assert [r["params"] for r in vm_daemon_requests() if r["method"] == "start_vm"] == [{"name": "one-172.30.0.11"}]


def test_pending_start_or_stop_shows_a_red_spinner(page: Page) -> None:
    set_vm_daemon(delays={"stop_vm": 2})
    open_page(page)
    first = vm_tabs(page).first

    choose_menu_item(first, page, "Stop")

    expect(first.get_by_label("Pending")).to_be_visible()
    expect(first.get_by_label("Pending")).to_have_class(re.compile(r"text-red-600"))
    expect(first.get_by_label("Stopped")).to_be_visible(timeout=5000)
    expect(first.get_by_label("Pending")).to_have_count(0)


def test_running_vm_menu_has_stop_and_no_start(page: Page) -> None:
    open_page(page)

    vm_tabs(page).first.click(button="right")

    expect(page.get_by_role("menuitem", name="Stop")).to_be_visible()
    expect(page.get_by_role("menuitem", name="Start")).to_have_count(0)


def test_start_error_shows_the_error_dialog_and_keeps_the_icon(page: Page) -> None:
    set_vm_daemon(machines=STOPPED_ELEVEN, errors={"start_vm": "name: unknown machine 'one-172.30.0.11'"})
    rpc("refresh_vms", {})
    open_page(page)
    first = vm_tabs(page).first
    expect(first.get_by_label("Stopped")).to_be_visible()

    choose_menu_item(first, page, "Start")

    close_error_dialog(page, "name: unknown machine 'one-172.30.0.11'")
    expect(first.get_by_label("Stopped")).to_be_visible()


def test_refresh_shows_a_machine_that_stopped_outside_vm_herd(page: Page) -> None:
    open_page(page)
    first = vm_tabs(page).first
    expect(first.get_by_label("Idle")).to_be_visible()
    set_vm_daemon(machines=STOPPED_ELEVEN)

    page.get_by_role("button", name="Refresh").click()

    expect(first.get_by_label("Stopped")).to_be_visible()
    expect(vm_tabs(page).nth(1).get_by_label("Idle")).to_be_visible()


def test_refresh_error_shows_the_error_dialog(page: Page) -> None:
    set_vm_daemon(errors={"list_vms": "Connection refused"})
    open_page(page)

    page.get_by_role("button", name="Refresh").click()

    close_error_dialog(page, "Connection refused")
    expect(vm_tabs(page).first.get_by_label("Idle")).to_be_visible()


def menu(page: Page) -> Locator:
    return page.get_by_role("menu")


def wait_for_vm_ip_request(name: str) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if {"name": name} in [r["params"] for r in vm_daemon_requests() if r["method"] == "vm_ip"]:
            return
        time.sleep(0.5)
    raise AssertionError(f"no vm_ip request for {name}")


def test_menu_of_a_known_vm_starts_with_its_ip(page: Page) -> None:
    open_page(page)

    vm_tabs(page).first.click(button="right")

    expect(menu(page).get_by_text("172.30.0.11")).to_be_visible()
    expect(menu(page).get_by_label("Resolving")).to_have_count(0)


def test_started_vm_waits_for_its_ip_and_then_shows_it(page: Page) -> None:
    ensure_vm(4, "ip-box")
    open_page(page)
    organization_tabs(page).nth(3).click()
    tab = vm_tabs(page).filter(has_text="ip-box")
    tab.click(button="right")
    expect(menu(page).get_by_text("Unknown IP")).to_be_visible()
    page.keyboard.press("Escape")

    choose_menu_item(tab, page, "Start")
    expect(tab.get_by_label("Waiting")).to_have_class(re.compile("text-purple-600"))
    tab.click(button="right")

    expect(menu(page).get_by_text("Waiting for IP")).to_be_visible()
    expect(menu(page).get_by_label("Resolving")).to_be_visible()
    wait_for_vm_ip_request("four-ip-box")

    set_vm_daemon(ips={"four-ip-box": "172.30.0.13"})

    expect(menu(page).get_by_text("172.30.0.13")).to_be_visible(timeout=10000)
    expect(menu(page).get_by_label("Resolving")).to_have_count(0)
    page.keyboard.press("Escape")
    tab.click()
    expect(page.locator("iframe:visible")).to_have_attribute("src", "http://172.30.0.13:3081/workspace")


def provision_item(page: Page) -> Locator:
    return menu(page).get_by_role("menuitem", name=re.compile("Provision"))


def terminal(page: Page) -> Locator:
    return page.get_by_role("dialog").locator("pre")


def start_and_resolve(page: Page, name: str, ip: str) -> Locator:
    ensure_vm(4, name)
    open_page(page)
    organization_tabs(page).nth(3).click()
    tab = vm_tabs(page).filter(has_text=name)
    choose_menu_item(tab, page, "Start")
    wait_for_vm_ip_request(f"four-{name}")
    set_vm_daemon(ips={f"four-{name}": ip})
    tab.click(button="right")
    expect(menu(page).get_by_text(ip)).to_be_visible(timeout=10000)
    return tab


def test_first_ip_provisions_the_vm_and_the_dialog_shows_the_output(page: Page) -> None:
    start_and_resolve(page, "prov-box", "172.30.0.13")

    running = provision_item(page).filter(has=page.get_by_label("Provisioning"))
    expect(running).to_have_text("Provisioning")
    expect(provision_item(page)).to_have_text("Provisioned", timeout=20000)
    expect(menu(page).get_by_label("Done")).to_have_class(re.compile("text-green-600"))

    provision_item(page).click()

    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_role("heading")).to_have_text("prov-box: Provisioned")
    expect(terminal(page)).to_contain_text(
        "Provisioning 172.30.0.13: 172.30.0.1:/data/workdir/four/prov-box on /root/work, "
        "172.30.0.1:/dev/claude on /root/.claude, key /ssh/id_rsa.pub"
    )
    expect(terminal(page)).to_contain_text("PLAY RECAP")
    expect(dialog.get_by_role("button", name="Provision again")).to_be_visible()

    dialog.get_by_role("button", name="Close").click()

    expect(dialog).to_have_count(0)


def test_vm_waits_until_its_provision_ends(page: Page) -> None:
    tab = start_and_resolve(page, "wait-box", "172.30.0.13")

    expect(provision_item(page)).to_have_text("Provisioning")
    page.keyboard.press("Escape")

    expect(tab.get_by_label("Waiting")).to_be_visible()
    expect(tab.get_by_label("Idle")).to_be_visible(timeout=20000)


def workspace_loads(page: Page) -> list[str]:
    loads: list[str] = []

    def record(request: Request) -> None:
        if request.url == "http://172.30.0.13:3081/workspace":
            loads.append(request.url)

    page.on("request", record)
    return loads


def wait_for_loads(page: Page, loads: list[str], count: int) -> None:
    deadline = time.monotonic() + 5
    while len(loads) < count and time.monotonic() < deadline:
        page.wait_for_timeout(100)
    page.wait_for_timeout(500)
    assert len(loads) == count


def resolve_current(page: Page, name: str) -> Locator:
    ensure_vm(4, name)
    open_page(page)
    organization_tabs(page).nth(3).click()
    tab = vm_tabs(page).filter(has_text=name)
    tab.click()
    return tab


def resolve(page: Page, tab: Locator, name: str) -> None:
    choose_menu_item(tab, page, "Start")
    wait_for_vm_ip_request(f"four-{name}")
    set_vm_daemon(ips={f"four-{name}": "172.30.0.13"})
    tab.click(button="right")
    expect(provision_item(page)).to_have_text("Provisioned", timeout=20000)


def restart_codeg(ip: str) -> None:
    set_available(ip, False)
    time.sleep(3)
    set_available(ip, True)


def test_codeg_return_reloads_the_current_iframe_once(page: Page) -> None:
    loads = workspace_loads(page)
    open_page(page)
    organization_tabs(page).nth(1).click()
    wait_for_loads(page, loads, 1)

    restart_codeg("172.30.0.13")

    wait_for_loads(page, loads, 2)


def test_codeg_return_reloads_a_hidden_iframe_and_not_the_current_one(page: Page) -> None:
    loads = workspace_loads(page)
    current_loads: list[str] = []
    page.on("request", lambda request: current_loads.append(request.url) if "172.30.0.11:3081" in request.url else None)
    open_page(page)
    organization_tabs(page).nth(1).click()
    wait_for_loads(page, loads, 1)
    organization_tabs(page).first.click()

    restart_codeg("172.30.0.13")

    wait_for_loads(page, loads, 2)
    assert current_loads == ["http://172.30.0.11:3081/workspace"]


def test_codeg_return_loads_no_iframe_of_a_tab_never_visited(page: Page) -> None:
    loads = workspace_loads(page)
    open_page(page)

    restart_codeg("172.30.0.13")
    page.wait_for_timeout(3000)

    wait_for_loads(page, loads, 0)
    organization_tabs(page).nth(1).click()
    wait_for_loads(page, loads, 1)


def menu_items(page: Page) -> Locator:
    return menu(page).get_by_role("menuitem")


def test_menu_items_follow_the_order_with_icons(page: Page) -> None:
    tab = start_and_resolve(page, "order-box", "172.30.0.13")
    expect(provision_item(page)).to_have_text("Provisioned", timeout=20000)

    expect(menu(page)).to_contain_text(re.compile(r"^172\.30\.0\.13 \(order-box\)Four"))
    expect(menu(page).locator('[data-slot="context-menu-label"]')).to_have_text(["172.30.0.13 (order-box)", "Four"])
    expect(menu_items(page)).to_have_text(["Mount", "Stop", "Provisioned", "Rename", "Delete"])
    for name in ["Mount", "Stop", "Rename", "Delete"]:
        expect(menu(page).get_by_role("menuitem", name=name).locator("svg")).to_have_count(1)
    delete = menu(page).get_by_role("menuitem", name="Delete")
    expect(delete).to_have_attribute("data-variant", "destructive")
    red = delete.evaluate("item => getComputedStyle(item).color")
    assert delete.locator("svg").evaluate("icon => getComputedStyle(icon).color") == red
    assert menu(page).get_by_role("menuitem", name="Rename").evaluate("item => getComputedStyle(item).color") != red

    page.get_by_role("menuitem", name="Stop").click()
    expect(tab.get_by_label("Stopped")).to_be_visible()
    tab.click(button="right")
    expect(menu_items(page)).to_have_text(["Mount", "Start", "Rename", "Delete"])


def test_pet_menu_has_stop_and_delete(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(1).click()

    vm_tabs(page).first.click(button="right")

    expect(menu_items(page)).to_have_text(["Stop", "Delete"])


def test_pet_menu_shows_the_ip_without_the_name(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(1).click()

    vm_tabs(page).first.click(button="right")

    expect(menu(page)).to_contain_text(re.compile(r"^172\.30\.0\.13"))
    expect(menu(page)).not_to_contain_text("(")


def test_cattle_menu_has_no_template_line_for_a_seeded_vm(page: Page) -> None:
    open_page(page)

    vm_tabs(page).first.click(button="right")

    expect(menu(page).locator('[data-slot="context-menu-label"]')).to_have_text(["172.30.0.11 (172.30.0.11)"])


def test_pet_menu_has_no_template_line(page: Page) -> None:
    params = {"template": "Five", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}
    rpc("create_vm", {"organization_id": 5, "name": "pet-box", **params})
    open_page(page)
    organization_tabs(page).nth(4).click()

    vm_tabs(page).filter(has_text="pet-box").click(button="right")

    expect(menu(page).locator('[data-slot="context-menu-label"]')).to_have_count(1)
    expect(menu(page)).not_to_contain_text("Five")


def test_cattle_menu_shows_the_name_after_a_missing_ip(page: Page) -> None:
    tab = resolve_current(page, "name-box")

    tab.click(button="right")

    expect(menu(page)).to_contain_text(re.compile(r"^Unknown IP \(name-box\)"))


def test_renamed_cattle_menu_still_shows_the_name(page: Page) -> None:
    open_page(page)
    rename_first_tab(page, "build box")
    page.keyboard.press("Enter")
    expect(vm_tabs(page)).to_have_text(["build box", "172.30.0.12"])

    vm_tabs(page).first.click(button="right")

    expect(menu(page)).to_contain_text(re.compile(r"^172\.30\.0\.11 \(172\.30\.0\.11\)"))


def test_menu_of_a_stopped_vm_has_icons(page: Page) -> None:
    tab = resolve_current(page, "icon-box")

    tab.click(button="right")

    expect(menu_items(page)).to_have_text(["Mount", "Start", "Rename", "Delete"])
    for name in ["Mount", "Start", "Rename", "Delete"]:
        expect(menu(page).get_by_role("menuitem", name=name).locator("svg")).to_have_count(1)


def test_tab_bar_shows_the_ip_of_the_current_vm(page: Page) -> None:
    open_page(page)

    expect(page.get_by_label("IP", exact=True)).to_have_text("172.30.0.11")
    vm_tabs(page).nth(1).click()
    expect(page.get_by_label("IP", exact=True)).to_have_text("172.30.0.12")


def test_tab_bar_shows_the_ip_once_it_arrives(page: Page) -> None:
    tab = resolve_current(page, "bar-box")
    expect(page.get_by_label("IP", exact=True)).to_have_count(0)

    choose_menu_item(tab, page, "Start")
    wait_for_vm_ip_request("four-bar-box")
    set_vm_daemon(ips={"four-bar-box": "172.30.0.13"})

    expect(page.get_by_label("IP", exact=True)).to_have_text("172.30.0.13", timeout=10000)


def test_failed_provision_runs_again_from_the_dialog_and_reaches_another_browser(page: Page, browser: Browser) -> None:
    start_and_resolve(page, "fail-box", "172.30.0.99")
    expect(provision_item(page)).to_have_text("Provision failed", timeout=20000)
    expect(menu(page).get_by_label("Failed")).to_have_class(re.compile("text-red-600"))
    red = menu(page).get_by_label("Failed").evaluate("icon => getComputedStyle(icon).color")
    provision_item(page).hover()
    expect(menu(page).get_by_label("Failed")).to_have_css("color", red)
    other = browser.new_context().new_page()
    other.goto("http://frontend/")
    organization_tabs(other).nth(3).click()
    vm_tabs(other).filter(has_text="fail-box").click(button="right")
    expect(provision_item(other)).to_have_text("Provision failed")

    provision_item(page).click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_role("heading")).to_have_text("fail-box: Provision failed")
    expect(terminal(page)).to_contain_text("boom")
    dialog.get_by_role("button", name="Provision again").click()

    expect(dialog.get_by_role("heading")).to_have_text("fail-box: Provisioning")
    expect(dialog.get_by_role("button", name="Provision again")).to_have_count(0)
    expect(dialog.get_by_role("button", name="Close")).to_be_visible()
    expect(provision_item(other)).to_have_text("Provisioning")
    expect(dialog.get_by_role("heading")).to_have_text("fail-box: Provision failed", timeout=20000)
    expect(provision_item(other)).to_have_text("Provision failed")
    expect(dialog.get_by_role("button", name="Provision again")).to_be_visible()
    text = terminal(page).inner_text()
    assert text.count("PLAY RECAP") == 1
    assert "boom" in text
    other.close()


def vm_id(name: str) -> int:
    ids: list[int] = [vm["id"] for vm in rpc("list_vms", {})["result"] if vm["name"] == name]
    return ids[0]


def test_provision_again_error_shows_the_error_dialog(page: Page) -> None:
    start_and_resolve(page, "gone-box", "172.30.0.99")
    expect(provision_item(page)).to_have_text("Provision failed", timeout=20000)
    provision_item(page).click()
    dialog = page.get_by_role("dialog")
    expect(dialog.get_by_role("button", name="Provision again")).to_be_visible()
    id = vm_id("gone-box")
    rpc("delete_vm", {"id": id})

    dialog.get_by_role("button", name="Provision again").click()

    close_error_dialog(page, "Invalid params")


def test_vm_that_was_never_provisioned_has_no_provision_item(page: Page) -> None:
    open_page(page)

    vm_tabs(page).first.click(button="right")

    expect(menu(page).get_by_text("172.30.0.11")).to_be_visible()
    expect(provision_item(page)).to_have_count(0)


def mounted_at_four(name: str) -> dict[str, Any]:
    return {
        "type": "cattle",
        "src": f"/data/workdir/four/{name}",
        "overlay": None,
        "dst": "/dev/four",
        "squash": {"uid": 1000, "gid": 1000},
    }


def open_four(page: Page, *names: str) -> None:
    for name in names:
        ensure_vm(4, name)
    open_page(page)
    organization_tabs(page).nth(3).click()


def confirm_delete(page: Page, name: str) -> None:
    choose_menu_item(vm_tabs(page).filter(has_text=name), page, "Delete")
    page.get_by_role("dialog", name=f"Delete {name}?").get_by_role("button", name="Delete").click()


def test_delete_after_confirmation_removes_the_tab_the_machine_and_the_mount(page: Page) -> None:
    set_daemon(None, mounts=[mounted_at_four("doomed")])
    open_four(page, "doomed")

    confirm_delete(page, "doomed")

    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(vm_tabs(page).filter(has_text="doomed")).to_have_count(0)
    assert [r["params"] for r in vm_daemon_requests() if r["method"] == "destroy_vm"] == [{"name": "four-doomed"}]
    assert [r["params"] for r in daemon_requests() if r["method"] == "umount"] == [{"dst": "/dev/four"}]
    assert [r["method"] for r in daemon_requests() if r["method"] in ("bind", "unbind")] == ["bind", "unbind"]
    assert [r["params"] for r in daemon_requests() if r["method"] == "unbind"] == [{"dst": "/data/workdir/four/doomed"}]


def test_cancel_keeps_the_vm(page: Page) -> None:
    open_four(page, "spared")

    choose_menu_item(vm_tabs(page).filter(has_text="spared"), page, "Delete")
    page.get_by_role("dialog", name="Delete spared?").get_by_role("button", name="Cancel").click()

    expect(page.get_by_role("dialog")).to_have_count(0)
    expect(vm_tabs(page).filter(has_text="spared")).to_have_count(1)
    assert [r for r in vm_daemon_requests() if r["method"] == "destroy_vm"] == []


def test_failed_delete_shows_the_error_and_a_second_delete_finishes(page: Page) -> None:
    open_four(page, "stubborn")
    set_vm_daemon(errors={"destroy_vm": "VBoxManage: error"})

    confirm_delete(page, "stubborn")

    close_error_dialog(page, "VBoxManage: error")
    expect(vm_tabs(page).filter(has_text="stubborn")).to_have_count(1)

    set_vm_daemon()
    confirm_delete(page, "stubborn")

    expect(vm_tabs(page).filter(has_text="stubborn")).to_have_count(0)


def test_pending_delete_shows_a_red_spinner(page: Page) -> None:
    open_four(page, "slow-doom")
    set_vm_daemon(delays={"destroy_vm": 2})
    tab = vm_tabs(page).filter(has_text="slow-doom")

    confirm_delete(page, "slow-doom")

    expect(tab.get_by_label("Pending")).to_be_visible()
    expect(tab).to_have_count(0, timeout=5000)


def test_deleting_the_current_tab_makes_the_first_tab_current(page: Page) -> None:
    open_four(page, "keeper", "current-doom")
    vm_tabs(page).filter(has_text="current-doom").click()

    confirm_delete(page, "current-doom")

    expect(vm_tabs(page).filter(has_text="current-doom")).to_have_count(0)
    expect(vm_tabs(page).first).to_have_attribute("aria-selected", "true")


def test_delete_reaches_another_browser(page: Page, browser: Browser) -> None:
    open_four(page, "far-doom")
    other = browser.new_context().new_page()
    other.goto("http://frontend/")
    organization_tabs(other).nth(3).click()
    expect(vm_tabs(other).filter(has_text="far-doom")).to_have_count(1)

    confirm_delete(page, "far-doom")

    expect(vm_tabs(other).filter(has_text="far-doom")).to_have_count(0)
    other.close()


def record_frames(page: Page, event: Literal["framesent", "framereceived"]) -> list[str]:
    frames: list[str] = []
    page.on("websocket", lambda socket: socket.on(event, lambda frame: frames.append(str(frame))))
    return frames


def wait_for_frame(page: Page, frames: list[str], text: str) -> None:
    for _ in range(50):
        if [frame for frame in frames if text in frame]:
            return
        page.wait_for_timeout(100)
    raise AssertionError(f"no frame contains {text}")


def drag(page: Page, tab: Locator, onto: Locator, release: bool = True) -> None:
    source = tab.bounding_box()
    target = onto.bounding_box()
    assert source is not None and target is not None
    y = source["y"] + source["height"] / 2
    start = source["x"] + source["width"] / 2
    target_center = target["x"] + target["width"] / 2
    if target["x"] > source["x"]:
        end = start + target_center + 4 - (source["x"] + source["width"])
    else:
        end = start + target_center - 4 - source["x"]
    page.mouse.move(start, y)
    page.mouse.down()
    page.mouse.move(end, y, steps=20)
    if release:
        page.mouse.up()


def colors(tab: Locator) -> list[str]:
    values: list[str] = tab.evaluate("tab => [getComputedStyle(tab).backgroundColor, getComputedStyle(tab).color]")
    return values


def test_drag_moves_an_organization_tab_to_the_front_and_the_order_persists(page: Page) -> None:
    received = record_frames(page, "framereceived")
    open_page(page)

    drag(page, organization_tabs(page).nth(2), organization_tabs(page).first)

    expect(organization_tabs(page)).to_have_text(["Three", "One", "Two", "Four", "Five"])
    wait_for_frame(page, received, "organizations_reordered")
    page.reload()
    expect(organization_tabs(page)).to_have_text(["Three", "One", "Two", "Four", "Five"])


def test_held_drag_shows_the_new_order_before_the_release(page: Page) -> None:
    sent = record_frames(page, "framesent")
    received = record_frames(page, "framereceived")
    open_page(page)

    drag(page, organization_tabs(page).first, organization_tabs(page).nth(1), release=False)

    expect(organization_tabs(page)).to_have_text(["Two", "One", "Three", "Four", "Five"])
    assert [frame for frame in sent if "reorder" in frame] == []
    page.mouse.up()
    wait_for_frame(page, received, "organizations_reordered")
    page.reload()
    expect(organization_tabs(page)).to_have_text(["Two", "One", "Three", "Four", "Five"])


def test_drag_swaps_two_vm_tabs_and_the_order_persists(page: Page) -> None:
    received = record_frames(page, "framereceived")
    open_page(page)

    drag(page, vm_tabs(page).nth(1), vm_tabs(page).first)

    expect(vm_tabs(page)).to_have_text(["172.30.0.12", "172.30.0.11"])
    wait_for_frame(page, received, "vms_reordered")
    page.reload()
    expect(vm_tabs(page)).to_have_text(["172.30.0.12", "172.30.0.11"])


def test_drag_of_the_current_tab_keeps_it_current_and_reloads_no_iframe(page: Page) -> None:
    open_page(page)
    page.frame_locator("iframe:visible").locator("#scratch").fill("first")
    vm_tabs(page).nth(1).click()
    page.frame_locator("iframe:visible").locator("#scratch").fill("second")
    vm_tabs(page).first.click()

    drag(page, vm_tabs(page).first, vm_tabs(page).nth(1))

    expect(vm_tabs(page)).to_have_text(["172.30.0.12", "172.30.0.11"])
    expect(vm_tabs(page).nth(1)).to_have_attribute("aria-selected", "true")
    expect(page.frame_locator("iframe:visible").locator("#scratch")).to_have_value("first")
    vm_tabs(page).first.click()
    expect(page.frame_locator("iframe:visible").locator("#scratch")).to_have_value("second")


def test_drag_selects_neither_a_vm_tab_nor_an_organization_tab(page: Page) -> None:
    open_page(page)

    drag(page, vm_tabs(page).nth(1), vm_tabs(page).first)
    expect(vm_tabs(page)).to_have_text(["172.30.0.12", "172.30.0.11"])
    drag(page, organization_tabs(page).nth(2), organization_tabs(page).first)
    expect(organization_tabs(page)).to_have_text(["Three", "One", "Two", "Four", "Five"])

    expect(vm_tabs(page).filter(has_text="172.30.0.11")).to_have_attribute("aria-selected", "true")
    expect(page.locator("iframe:visible")).to_have_attribute("src", "http://172.30.0.11:3081/workspace")
    expect(organization_tabs(page).filter(has_text="One")).to_have_attribute("aria-selected", "true")


def test_hover_changes_the_colors_of_inactive_tabs_only(page: Page) -> None:
    open_page(page)
    tabs = [vm_tabs(page).first, organization_tabs(page).first]
    before = [colors(tab) for tab in tabs]
    inactive_before = colors(vm_tabs(page).nth(1))

    for tab in tabs:
        tab.hover()
        page.wait_for_timeout(300)
        assert colors(tab) == before[tabs.index(tab)]
    vm_tabs(page).nth(1).hover()
    page.wait_for_timeout(300)

    assert colors(vm_tabs(page).nth(1)) != inactive_before


def test_drag_back_to_the_start_sends_no_reorder(page: Page) -> None:
    sent = record_frames(page, "framesent")
    open_page(page)
    box = organization_tabs(page).first.bounding_box()
    assert box is not None
    x = box["x"] + box["width"] / 2
    y = box["y"] + box["height"] / 2

    page.mouse.move(x, y)
    page.mouse.down()
    page.mouse.move(x + 8, y, steps=4)
    page.mouse.move(x, y, steps=4)
    page.mouse.up()
    organization_tabs(page).nth(1).click()

    expect(organization_tabs(page).nth(1)).to_have_attribute("aria-selected", "true")
    expect(organization_tabs(page)).to_have_text(["One", "Two", "Three", "Four", "Five"])
    assert [frame for frame in sent if "reorder" in frame] == []


def test_rejected_reorder_shows_the_error_dialog_and_puts_the_tabs_back(page: Page) -> None:
    ensure_vm(4, "drag-a")
    ensure_vm(4, "drag-b")

    def hide_created_vms(route: WebSocketRoute) -> None:
        server = route.connect_to_server()

        def forward(message: str | bytes) -> None:
            if "vm_created" not in str(message):
                route.send(message)

        server.on_message(forward)

    page.route_web_socket("**/rpc", hide_created_vms)
    open_page(page)
    organization_tabs(page).nth(3).click()
    expect(vm_tabs(page).filter(has_text="drag-b")).to_have_count(1)
    before = vm_tabs(page).all_inner_texts()
    ensure_vm(4, "drag-c")

    drag(page, vm_tabs(page).nth(1), vm_tabs(page).first)

    close_error_dialog(page, "Invalid params")
    expect(vm_tabs(page)).to_have_text(before)


def test_reorders_reach_another_browser(page: Page, browser: Browser) -> None:
    other = browser.new_context().new_page()
    other.goto("http://frontend/")
    expect(vm_tabs(other)).to_have_text(["172.30.0.11", "172.30.0.12"])
    open_page(page)

    drag(page, organization_tabs(page).nth(2), organization_tabs(page).first)
    expect(organization_tabs(page)).to_have_text(["Three", "One", "Two", "Four", "Five"])
    drag(page, vm_tabs(page).nth(1), vm_tabs(page).first)

    expect(organization_tabs(other)).to_have_text(["Three", "One", "Two", "Four", "Five"])
    expect(vm_tabs(other)).to_have_text(["172.30.0.12", "172.30.0.11"])
    other.close()


def stored_selection() -> dict[int, tuple[bool, int | None]]:
    items = rpc("list_organizations", {})["result"]
    return {item["id"]: (item["active"], item["active_vm_id"]) for item in items}


def wait_for_stored(organization_id: int, active: bool, vm_name: str | None) -> None:
    expected = None
    if vm_name is not None:
        expected = vm_id(vm_name)
    deadline = time.monotonic() + 5
    while stored_selection()[organization_id] != (active, expected):
        if time.monotonic() > deadline:
            raise AssertionError(f"organization {organization_id} has {stored_selection()[organization_id]}")
        time.sleep(0.1)


def test_reload_keeps_the_current_vm_tab(page: Page) -> None:
    open_page(page)

    vm_tabs(page).nth(1).click()
    wait_for_stored(1, True, "172.30.0.12")
    page.reload()

    expect(vm_tabs(page)).to_have_text(["172.30.0.11", "172.30.0.12"])
    expect(vm_tabs(page).nth(1)).to_have_attribute("aria-selected", "true")
    expect(page.locator("iframe:visible")).to_have_attribute("src", "http://172.30.0.12:3081/workspace")


def test_reload_keeps_the_organization(page: Page) -> None:
    open_page(page)

    organization_tabs(page).nth(1).click()
    wait_for_stored(2, True, "172.30.0.13")
    page.reload()

    expect(organization_tabs(page).nth(1)).to_have_attribute("aria-selected", "true")
    expect(vm_tabs(page)).to_have_text(["172.30.0.13"])


def test_stored_vm_of_another_organization_is_current_after_a_reload(page: Page) -> None:
    open_four(page, "store-a", "store-b")
    vm_tabs(page).filter(has_text="store-b").click()
    organization_tabs(page).first.click()
    wait_for_stored(1, True, "172.30.0.11")
    wait_for_stored(4, False, "store-b")

    page.reload()
    expect(organization_tabs(page).first).to_have_attribute("aria-selected", "true")
    organization_tabs(page).nth(3).click()

    expect(vm_tabs(page).filter(has_text="store-b")).to_have_attribute("aria-selected", "true")


def test_deleted_stored_vm_leaves_the_first_vm_current_after_a_reload(page: Page) -> None:
    open_four(page, "kept-a", "deleted-b")
    vm_tabs(page).filter(has_text="deleted-b").click()
    wait_for_stored(4, True, "deleted-b")
    confirm_delete(page, "deleted-b")
    expect(vm_tabs(page).filter(has_text="deleted-b")).to_have_count(0)

    page.reload()

    expect(organization_tabs(page).nth(3)).to_have_attribute("aria-selected", "true")
    expect(vm_tabs(page).first).to_have_attribute("aria-selected", "true")


def test_drag_stores_no_vm(page: Page) -> None:
    sent = record_frames(page, "framesent")
    open_page(page)

    drag(page, vm_tabs(page).nth(1), vm_tabs(page).first)

    expect(vm_tabs(page)).to_have_text(["172.30.0.12", "172.30.0.11"])
    wait_for_frame(page, sent, "reorder_vms")
    assert [frame for frame in sent if "activate" in frame] == []


def test_other_open_page_keeps_its_organization_until_its_reload(page: Page, browser: Browser) -> None:
    other = browser.new_context().new_page()
    other.goto("http://frontend/")
    expect(vm_tabs(other)).to_have_text(["172.30.0.11", "172.30.0.12"])
    open_page(page)

    organization_tabs(page).nth(1).click()
    wait_for_stored(2, True, "172.30.0.13")

    expect(organization_tabs(other).first).to_have_attribute("aria-selected", "true")
    other.reload()
    expect(organization_tabs(other).nth(1)).to_have_attribute("aria-selected", "true")
    other.close()


def test_control_tab_starts_the_organization_row(page: Page) -> None:
    open_page(page)

    expect(page.get_by_role("tablist").first.get_by_role("tab").first).to_have_text("Control")


def test_control_tab_shows_the_control_codeg_without_vm_tabs(page: Page) -> None:
    open_page(page)

    page.get_by_role("tab", name="Control").click()

    expect(page.get_by_role("tab", name="Control")).to_have_attribute("aria-selected", "true")
    expect(page.get_by_role("tablist")).to_have_count(1)
    expect(page.locator("iframe:visible")).to_have_attribute("src", "http://control-codeg:3080/workspace")
    expect(page.frame_locator("iframe:visible").locator("h1")).to_have_text("codeg workspace control-codeg")
    expect(page.get_by_label("IP")).to_have_count(0)


def test_control_iframe_keeps_its_state(page: Page) -> None:
    open_page(page)
    page.get_by_role("tab", name="Control").click()
    page.frame_locator("iframe:visible").locator("#scratch").fill("plan")

    organization_tabs(page).nth(1).click()
    expect(vm_tabs(page)).to_have_text(["172.30.0.13"])
    page.get_by_role("tab", name="Control").click()

    expect(page.frame_locator("iframe:visible").locator("#scratch")).to_have_value("plan")


def test_control_indicator_follows_the_control_codeg(page: Page) -> None:
    open_page(page)
    control = page.get_by_role("tab", name="Control")
    expect(control.get_by_label("Idle")).to_be_visible()

    set_statuses("control-codeg", ["in_progress"])

    expect(control.get_by_label("Busy")).to_be_visible(timeout=5000)
    expect(organization_tabs(page).first.get_by_label("Idle")).to_be_visible()
    set_statuses("control-codeg", ["pending_review"])
    expect(control.get_by_label("Idle")).to_be_visible(timeout=5000)


def test_control_tab_has_no_menu_and_does_not_move(page: Page) -> None:
    open_page(page)
    row = page.get_by_role("tablist").first.get_by_role("tab")
    expect(row.first).to_have_text("Control")

    page.get_by_role("tab", name="Control").click(button="right")
    expect(page.get_by_role("menu")).to_have_count(0)
    drag(page, page.get_by_role("tab", name="Control"), organization_tabs(page).last)
    expect(row.first).to_have_text("Control")
    drag(page, organization_tabs(page).last, page.get_by_role("tab", name="Control"))
    expect(row.first).to_have_text("Control")


def test_reload_after_control_opens_the_stored_organization(page: Page) -> None:
    open_page(page)
    organization_tabs(page).nth(1).click()
    wait_for_stored(2, True, "172.30.0.13")

    page.get_by_role("tab", name="Control").click()
    page.reload()

    expect(organization_tabs(page).nth(1)).to_have_attribute("aria-selected", "true")
    expect(vm_tabs(page)).to_have_text(["172.30.0.13"])


class RpcLink:
    def __init__(self, page: Page) -> None:
        self.up = True
        self.routes: list[WebSocketRoute] = []
        page.route_web_socket("**/rpc", self.route)

    def route(self, route: WebSocketRoute) -> None:
        if not self.up:
            route.close()
            return
        route.connect_to_server()
        self.routes.append(route)

    def drop(self) -> None:
        self.up = False
        for route in self.routes:
            route.close()
        self.routes.clear()


def test_notifications_arrive_after_a_reconnect(page: Page) -> None:
    link = RpcLink(page)
    loads: list[str] = []
    page.on("request", lambda request: loads.append(request.url) if "172.30.0.11:3081" in request.url else None)
    open_page(page)
    expect(vm_tabs(page).first.get_by_label("Idle")).to_be_visible()

    link.drop()
    set_statuses("172.30.0.11", ["in_progress"])
    page.wait_for_timeout(3000)
    expect(vm_tabs(page).first.get_by_label("Idle")).to_be_visible()
    link.up = True

    expect(vm_tabs(page).first.get_by_label("Busy")).to_be_visible(timeout=10000)
    set_statuses("172.30.0.11", ["pending_review"])
    expect(vm_tabs(page).first.get_by_label("Idle")).to_be_visible(timeout=10000)
    assert loads == ["http://172.30.0.11:3081/workspace"]


def test_vm_created_while_disconnected_appears_after_a_reconnect(page: Page) -> None:
    link = RpcLink(page)
    rpc("activate_organization", {"id": 4})
    page.goto("/")
    expect(organization_tabs(page).nth(3)).to_have_attribute("aria-selected", "true")

    link.drop()
    ensure_vm(4, "gap-box")
    page.wait_for_timeout(1000)
    expect(vm_tabs(page).filter(has_text="gap-box")).to_have_count(0)
    link.up = True

    expect(vm_tabs(page).filter(has_text="gap-box")).to_have_count(1, timeout=10000)
    rpc("delete_vm", {"id": vm_id("gap-box")})


def test_mount_while_disconnected_shows_not_connected(page: Page) -> None:
    link = RpcLink(page)
    open_page(page)
    link.drop()
    page.wait_for_timeout(500)

    choose_menu_item(vm_tabs(page).first, page, "Mount")

    close_error_dialog(page, "Not connected")
