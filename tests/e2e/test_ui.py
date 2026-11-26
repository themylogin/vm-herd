from collections.abc import Iterator
import json
import re
import time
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


def set_vm_daemon(**state: Any) -> None:
    httpx2.post("http://vm-herd-vm:8743/control/state", json=state).raise_for_status()


def vm_daemon_requests() -> list[dict[str, Any]]:
    requests: list[dict[str, Any]] = httpx2.get("http://vm-herd-vm:8743/control/requests").json()
    return requests


def rpc(method: str, params: dict[str, Any]) -> None:
    with connect("ws://frontend/rpc") as socket:
        socket.send(json.dumps({"jsonrpc": "2.0", "method": method, "params": params, "id": 1}))
        while "id" not in json.loads(socket.recv()):
            pass


def ensure_vm(organization_id: int, name: str) -> None:
    params = {"template": "Four", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}
    rpc("create_vm", {"organization_id": organization_id, "name": name, **params})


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
    set_daemon(None)
    set_vm_daemon()
    rpc("refresh_vms", {})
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


def test_create_sends_the_fields_and_the_new_tab_is_stopped(page: Page) -> None:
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
    expect(created.get_by_label("Stopped")).to_be_visible()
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

    expect(first.get_by_label("Idle")).to_be_visible()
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


def test_start_error_shows_an_alert_and_keeps_the_icon(page: Page) -> None:
    set_vm_daemon(machines=STOPPED_ELEVEN, errors={"start_vm": "name: unknown machine 'one-172.30.0.11'"})
    rpc("refresh_vms", {})
    messages: list[str] = []

    def record_alert(dialog: Dialog) -> None:
        messages.append(dialog.message)
        dialog.accept()

    page.on("dialog", record_alert)
    open_page(page)
    first = vm_tabs(page).first
    expect(first.get_by_label("Stopped")).to_be_visible()

    choose_menu_item(first, page, "Start")

    expect(page.get_by_role("menuitem", name="Start")).to_have_count(0)
    assert messages == ["name: unknown machine 'one-172.30.0.11'"]
    expect(first.get_by_label("Stopped")).to_be_visible()


def test_refresh_shows_a_machine_that_stopped_outside_vm_herd(page: Page) -> None:
    open_page(page)
    first = vm_tabs(page).first
    expect(first.get_by_label("Idle")).to_be_visible()
    set_vm_daemon(machines=STOPPED_ELEVEN)

    page.get_by_role("button", name="Refresh").click()

    expect(first.get_by_label("Stopped")).to_be_visible()
    expect(vm_tabs(page).nth(1).get_by_label("Idle")).to_be_visible()


def test_refresh_error_shows_an_alert(page: Page) -> None:
    set_vm_daemon(errors={"list_vms": "Connection refused"})
    open_page(page)

    with page.expect_event("dialog") as alert:
        page.get_by_role("button", name="Refresh").click()

    assert alert.value.message == "Connection refused"
    alert.value.accept()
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
    expect(tab.get_by_label("Idle")).to_be_visible()
    tab.click(button="right")

    expect(menu(page).get_by_text("Waiting for IP")).to_be_visible()
    expect(menu(page).get_by_label("Resolving")).to_be_visible()
    wait_for_vm_ip_request("four-ip-box")

    set_vm_daemon(ips={"four-ip-box": "172.30.0.13"})

    expect(menu(page).get_by_text("172.30.0.13")).to_be_visible(timeout=10000)
    expect(menu(page).get_by_label("Resolving")).to_have_count(0)
    page.keyboard.press("Escape")
    tab.click()
    expect(page.locator("iframe:visible")).to_have_attribute("src", "http://172.30.0.13:3080/workspace")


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


def test_vm_that_was_never_provisioned_has_no_provision_item(page: Page) -> None:
    open_page(page)

    vm_tabs(page).first.click(button="right")

    expect(menu(page).get_by_text("172.30.0.11")).to_be_visible()
    expect(provision_item(page)).to_have_count(0)
