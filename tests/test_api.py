import os
from pathlib import Path

import httpx2
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from starlette.testclient import TestClient

from tests.conftest import ANSIBLE, FakeVmHerdFs, FakeVmHerdVm, add_organization, add_vms
from vm_herd.app import create_app
from vm_herd.codeg import ConversationStatus
from vm_herd.jsonrpc import JsonRpcError
from vm_herd.models import Vm

TRUENAS = ("truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
PERSONAL = ("personal", "Personal", 1, "pet", "Ubuntu-CLI", "/home/themylogin/Dev/%s")
TRUENAS_VM = {
    "os_type": "Debian_64",
    "cpus": 4,
    "memory": 6144,
    "disks": 6,
    "disk_size": 16,
    "bridge_adapter": "enp3s0",
    "efi": True,
}
CREATE = {"template": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}
PET_CREATE = CREATE | {"template": "Ubuntu-CLI"}


def client(
    database_path: str, statuses: dict[str, list[ConversationStatus]], fs: FakeVmHerdFs, vm: FakeVmHerdVm
) -> TestClient:
    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        return statuses.get(ip, [])

    workdir = f"{Path(database_path).parent}/workdir"
    return TestClient(create_app(database_path, "/srv/vm-herd", workdir, fs, vm, fetch_statuses, ANSIBLE))


def running(*machines: str) -> FakeVmHerdVm:
    vm = FakeVmHerdVm()
    vm.machines = [{"name": machine, "state": "running"} for machine in machines]
    return vm


def with_templates() -> FakeVmHerdVm:
    vm = FakeVmHerdVm()
    vm.templates = [
        {
            "name": "TrueNAS-25.04",
            "template": {
                "workdir": "/root/work",
                "vm": TRUENAS_VM | {"cpus": 2, "memory": 4096, "disks": 2, "disk_size": 8},
            },
        },
        {"name": "TrueNAS-25.10", "template": {"workdir": "/root/work", "vm": TRUENAS_VM}},
        {"name": "Ubuntu-CLI", "template": {"workdir": "/srv/work", "vm": TRUENAS_VM | {"cpus": 2}}},
        {"name": "Other", "template": {"workdir": "/root/work", "vm": TRUENAS_VM}},
    ]
    return vm


def call(socket: object, method: str, params: dict[str, object], id: int = 1) -> None:
    socket.send_json({"jsonrpc": "2.0", "method": method, "params": params, "id": id})  # type: ignore[attr-defined]


def test_list_vms_returns_rows_in_id_order_with_busy_and_mounted_state(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 1, "192.168.0.254")
    add_vms(database_path, 2, "192.168.0.198")
    fs = FakeVmHerdFs()
    fs.items = [
        {"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/192.168.0.254", "dst": "/home/themylogin/Dev/truenas"}
    ]
    with client(database_path, {"192.168.0.254": ["in_progress"]}, fs, running("truenas-192.168.0.254")) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.receive_json()
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 1})
            assert socket.receive_json() == {
                "jsonrpc": "2.0",
                "result": [
                    {
                        "id": 1,
                        "organization_id": 1,
                        "name": "192.168.0.254",
                        "ip": "192.168.0.254",
                        "title": "192.168.0.254",
                        "busy": True,
                        "mounted": True,
                        "running": True,
                        "ip_pending": False,
                        "provision": None,
                    },
                    {
                        "id": 2,
                        "organization_id": 2,
                        "name": "192.168.0.198",
                        "ip": "192.168.0.198",
                        "title": "192.168.0.198",
                        "busy": False,
                        "mounted": False,
                        "running": False,
                        "ip_pending": False,
                        "provision": None,
                    },
                ],
                "id": 1,
            }


def test_rename_stores_title_and_notifies_every_client(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as renamer, test_client.websocket_connect("/rpc") as watcher:
            call(renamer, "rename_vm", {"id": 1, "title": "build box"})
            notification = {
                "jsonrpc": "2.0",
                "method": "vm_updated",
                "params": {
                    "id": 1,
                    "organization_id": 1,
                    "name": "192.168.0.254",
                    "ip": "192.168.0.254",
                    "title": "build box",
                    "busy": False,
                    "mounted": False,
                    "running": False,
                    "ip_pending": False,
                    "provision": None,
                },
            }
            assert renamer.receive_json() == notification
            assert renamer.receive_json() == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert watcher.receive_json() == notification

    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert socket.receive_json()["result"][0]["title"] == "build box"


def test_rename_of_unknown_vm_is_invalid_params(database_path: str) -> None:
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "rename_vm", {"id": 7, "title": "x"})
            assert socket.receive_json()["error"]["code"] == -32602


def test_unknown_method(database_path: str) -> None:
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "nope", "id": 1})
            assert socket.receive_json()["error"]["code"] == -32601


def test_busy_change_reaches_every_client(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    statuses: dict[str, list[ConversationStatus]] = {}
    with client(database_path, statuses, FakeVmHerdFs(), running("truenas-192.168.0.254")) as test_client:
        with test_client.websocket_connect("/rpc") as first, test_client.websocket_connect("/rpc") as second:
            statuses["192.168.0.254"] = ["in_progress"]
            notification = {
                "jsonrpc": "2.0",
                "method": "vm_updated",
                "params": {
                    "id": 1,
                    "organization_id": 1,
                    "name": "192.168.0.254",
                    "ip": "192.168.0.254",
                    "title": "192.168.0.254",
                    "busy": True,
                    "mounted": False,
                    "running": True,
                    "ip_pending": False,
                    "provision": None,
                },
            }
            assert first.receive_json() == notification
            assert second.receive_json() == notification


def test_list_organizations_orders_by_order_then_id_with_type(database_path: str) -> None:
    add_organization(database_path, *PERSONAL)
    add_organization(database_path, *TRUENAS)
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "list_organizations", "id": 1})
            assert socket.receive_json()["result"] == [
                {"id": 2, "name": "truenas", "title": "TrueNAS", "type": "cattle", "template": "TrueNAS-*"},
                {"id": 1, "name": "personal", "title": "Personal", "type": "pet", "template": "Ubuntu-CLI"},
            ]


def test_create_cattle_vm_returns_the_item_notifies_every_client_and_sends_no_mount(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    fs = FakeVmHerdFs()
    item = {
        "id": 1,
        "organization_id": 1,
        "name": "suspicious-cartwright",
        "ip": None,
        "title": "suspicious-cartwright",
        "busy": False,
        "mounted": False,
        "running": False,
        "ip_pending": False,
        "provision": None,
    }
    with client(database_path, {}, fs, with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as creator, test_client.websocket_connect("/rpc") as watcher:
            call(creator, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **CREATE})
            notification = {"jsonrpc": "2.0", "method": "vm_created", "params": item}
            assert creator.receive_json() == notification
            assert creator.receive_json() == {"jsonrpc": "2.0", "result": item, "id": 1}
            assert watcher.receive_json() == notification
            socket = creator
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert socket.receive_json()["result"] == [item]

    assert fs.calls == []
    assert os.path.isdir(f"{Path(database_path).parent}/workdir/truenas/suspicious-cartwright")


def test_create_sends_the_request_values_and_the_template_values_to_the_daemon(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    vm = with_templates()
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            params = {"template": "TrueNAS-25.10", "cpus": 2, "memory": 4096, "disks": 3, "disk_size": 32}
            call(socket, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **params})
            socket.receive_json()
            assert socket.receive_json()["result"]["running"] is False

    assert vm.calls == [
        (
            "create_vm",
            {
                "name": "truenas-suspicious-cartwright",
                "template": "TrueNAS-25.10",
                "os_type": "Debian_64",
                "cpus": 2,
                "memory": 4096,
                "disks": 3,
                "disk_size": 32,
                "bridge_adapter": "enp3s0",
                "efi": True,
            },
        )
    ]


def test_template_outside_the_glob_is_invalid_params_and_creates_nothing(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    vm = with_templates()
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "box", **PET_CREATE})
            error = socket.receive_json()["error"]
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            vms = socket.receive_json()["result"]

    assert error["code"] == -32602
    assert "Ubuntu-CLI" in error["message"]
    assert vms == []
    assert vm.calls == []
    assert not os.path.exists(f"{Path(database_path).parent}/workdir")


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (JsonRpcError("VBoxManage: error: Could not create the medium"), "VBoxManage: error"),
        (httpx2.ConnectError("Connection refused"), "Connection refused"),
    ],
)
def test_failed_machine_creation_leaves_nothing_and_notifies_nobody(
    database_path: str, error: Exception, message: str
) -> None:
    add_organization(database_path, *TRUENAS)
    vm = with_templates()
    vm.create_error = error
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as creator, test_client.websocket_connect("/rpc") as watcher:
            call(creator, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **CREATE})
            response = creator.receive_json()["error"]
            assert (response["code"], response["message"].startswith(message)) == (-32000, True)
            watcher.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert watcher.receive_json() == {"jsonrpc": "2.0", "result": [], "id": 2}

    assert not os.path.exists(f"{Path(database_path).parent}/workdir/truenas/suspicious-cartwright")


def test_list_templates_returns_the_matching_templates_with_their_defaults(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    with client(database_path, {}, FakeVmHerdFs(), with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "list_templates", {"organization_id": 1})
            assert socket.receive_json()["result"] == [
                {"name": "TrueNAS-25.04", "cpus": 2, "memory": 4096, "disks": 2, "disk_size": 8},
                {"name": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16},
            ]


def test_list_templates_of_unknown_organization_is_invalid_params(database_path: str) -> None:
    with client(database_path, {}, FakeVmHerdFs(), with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "list_templates", {"organization_id": 9})
            assert socket.receive_json()["error"]["code"] == -32602


def test_list_templates_with_the_daemon_down_fails(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    vm = FakeVmHerdVm()
    vm.error = httpx2.ConnectError("Connection refused")
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "list_templates", {"organization_id": 1})
            assert socket.receive_json()["error"] == {"code": -32000, "message": "Connection refused"}


def test_create_pet_vm_mounts_its_directory_at_dst_with_the_name(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    fs = FakeVmHerdFs()
    with client(database_path, {}, fs, with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 2, "name": "workstation", **PET_CREATE})
            socket.receive_json()
            assert socket.receive_json()["result"]["name"] == "workstation"

    assert fs.calls == [("pet", "/srv/vm-herd/workdir/personal/workstation", "/home/themylogin/Dev/workstation")]
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        assert session.scalar(select(Vm.workdir)) == "/srv/work"


def test_failed_pet_mount_keeps_the_vm_and_reports_the_daemon_error(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    fs = FakeVmHerdFs()
    fs.error = JsonRpcError("dst: not a directory")
    with client(database_path, {}, fs, with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 2, "name": "workstation", **PET_CREATE})
            assert socket.receive_json()["method"] == "vm_created"
            assert socket.receive_json()["error"] == {"code": -32000, "message": "dst: not a directory"}
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            vms = socket.receive_json()["result"]

    assert [(vm["name"], vm["mounted"]) for vm in vms] == [("workstation", False)]
    assert os.path.isdir(f"{Path(database_path).parent}/workdir/personal/workstation")


def test_daemon_down_on_pet_creation_names_the_connection_failure(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    fs = FakeVmHerdFs()
    fs.error = httpx2.ConnectError("Connection refused")
    with client(database_path, {}, fs, with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 2, "name": "workstation", **PET_CREATE})
            socket.receive_json()
            assert socket.receive_json()["error"] == {"code": -32000, "message": "Connection refused"}


def test_create_vm_in_unknown_organization_is_invalid_params(database_path: str) -> None:
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 9, "name": "x", **CREATE})
            assert socket.receive_json()["error"]["code"] == -32602


def test_duplicate_name_creates_nothing(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    with client(database_path, {}, FakeVmHerdFs(), with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "192.168.0.254", **CREATE})
            error = socket.receive_json()["error"]
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            vms = socket.receive_json()["result"]

    assert error["code"] == -32602
    assert "192.168.0.254" in error["message"]
    assert len(vms) == 1
    assert not os.path.exists(f"{Path(database_path).parent}/workdir")


def test_same_name_in_two_organizations_is_allowed(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, "other", "Other", 1, "cattle", "Other", "/home/themylogin/Dev/other")
    with client(database_path, {}, FakeVmHerdFs(), with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "box", **CREATE})
            socket.receive_json()
            assert "result" in socket.receive_json()
            call(socket, "create_vm", {"organization_id": 2, "name": "box", **(CREATE | {"template": "Other"})}, id=2)
            socket.receive_json()
            assert "result" in socket.receive_json()


def test_invalid_names_are_invalid_params(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            for name in ["", "a/b", ".", "..", "a\0b"]:
                call(socket, "create_vm", {"organization_id": 1, "name": name, **CREATE})
                assert socket.receive_json()["error"]["code"] == -32602, name


def test_existing_directory_blocks_the_name_and_leaves_no_row(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    os.makedirs(f"{Path(database_path).parent}/workdir/truenas/suspicious-cartwright")
    with client(database_path, {}, FakeVmHerdFs(), with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **CREATE})
            error = socket.receive_json()["error"]
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            vms = socket.receive_json()["result"]

    assert error["code"] == -32000
    assert "suspicious-cartwright" in error["message"]
    assert vms == []


def test_mount_marks_the_vm_and_unmarks_the_previous_one(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    fs = FakeVmHerdFs()
    fs.items = [
        {"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/192.168.0.254", "dst": "/home/themylogin/Dev/truenas"}
    ]
    with client(database_path, {}, fs, FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as mounter, test_client.websocket_connect("/rpc") as watcher:
            call(mounter, "mount_vm", {"id": 2})
            messages = [mounter.receive_json() for _ in range(3)]
            assert [(m["method"], m["params"]["id"], m["params"]["mounted"]) for m in messages[:2]] == [
                ("vm_updated", 1, False),
                ("vm_updated", 2, True),
            ]
            assert messages[2] == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert [watcher.receive_json()["params"]["id"] for _ in range(2)] == [1, 2]
            mounter.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert [vm["mounted"] for vm in mounter.receive_json()["result"]] == [False, True]

    assert fs.calls == [("cattle", "/srv/vm-herd/workdir/truenas/192.168.0.253", "/home/themylogin/Dev/truenas")]


def test_failed_mount_reports_the_daemon_error_and_keeps_the_state(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    fs = FakeVmHerdFs()
    fs.items = [
        {"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/192.168.0.254", "dst": "/home/themylogin/Dev/truenas"}
    ]
    with client(database_path, {}, fs, FakeVmHerdVm()) as test_client:
        fs.error = JsonRpcError("foreign mount at /home/themylogin/Dev/truenas")
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "mount_vm", {"id": 2})
            assert socket.receive_json()["error"] == {
                "code": -32000,
                "message": "foreign mount at /home/themylogin/Dev/truenas",
            }
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert [vm["mounted"] for vm in socket.receive_json()["result"]] == [True, False]


def test_mount_of_a_pet_or_unknown_vm_is_invalid_params(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 2, "192.168.0.198")
    fs = FakeVmHerdFs()
    with client(database_path, {}, fs, FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "mount_vm", {"id": 1})
            assert socket.receive_json()["error"]["code"] == -32602
            call(socket, "mount_vm", {"id": 7})
            assert socket.receive_json()["error"]["code"] == -32602

    assert fs.calls == []


def test_start_marks_the_vm_running_and_notifies_every_client(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    vm = FakeVmHerdVm()
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as starter, test_client.websocket_connect("/rpc") as watcher:
            call(starter, "start_vm", {"id": 1})
            notification = starter.receive_json()
            assert starter.receive_json() == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert watcher.receive_json() == notification
            starter.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            item = starter.receive_json()["result"][0]

    assert (item["running"], item["ip_pending"]) == (True, True)
    assert (notification["method"], notification["params"]["running"], notification["params"]["ip_pending"]) == (
        "vm_updated",
        True,
        True,
    )
    assert vm.calls == [("start_vm", {"name": "truenas-192.168.0.254"})]


def test_failed_start_reports_the_daemon_error_and_keeps_the_vm_stopped(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    vm = FakeVmHerdVm()
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        vm.error = JsonRpcError("name: unknown machine 'truenas-192.168.0.254'")
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "start_vm", {"id": 1})
            assert socket.receive_json()["error"] == {
                "code": -32000,
                "message": "name: unknown machine 'truenas-192.168.0.254'",
            }
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            item = socket.receive_json()["result"][0]

    assert (item["running"], item["ip_pending"]) == (False, False)


def test_stop_marks_the_vm_stopped_and_not_busy(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    vm = running("truenas-192.168.0.254")
    statuses: dict[str, list[ConversationStatus]] = {"192.168.0.254": ["in_progress"]}
    with client(database_path, statuses, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            assert socket.receive_json()["params"]["busy"] is True
            call(socket, "start_vm", {"id": 1}, id=3)
            assert socket.receive_json()["params"]["ip_pending"] is True
            socket.receive_json()
            call(socket, "stop_vm", {"id": 1})
            notification = socket.receive_json()
            assert socket.receive_json() == {"jsonrpc": "2.0", "result": None, "id": 1}
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            item = socket.receive_json()["result"][0]

    assert (notification["params"]["running"], notification["params"]["busy"]) == (False, False)
    assert (item["running"], item["busy"], item["ip_pending"]) == (False, False, False)
    assert vm.calls == [("start_vm", {"name": "truenas-192.168.0.254"}), ("stop_vm", {"name": "truenas-192.168.0.254"})]


def test_failed_stop_keeps_the_vm_running(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    vm = running("truenas-192.168.0.254")
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        vm.error = JsonRpcError("VBoxManage: error")
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "stop_vm", {"id": 1})
            assert socket.receive_json()["error"] == {"code": -32000, "message": "VBoxManage: error"}
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert socket.receive_json()["result"][0]["running"] is True


def test_start_or_stop_of_unknown_vm_is_invalid_params(database_path: str) -> None:
    vm = FakeVmHerdVm()
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "start_vm", {"id": 7})
            assert socket.receive_json()["error"]["code"] == -32602
            call(socket, "stop_vm", {"id": 7})
            assert socket.receive_json()["error"]["code"] == -32602

    assert vm.calls == []


def test_refresh_notifies_changed_vms_only_and_clears_their_pending_ip(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    vm = running("truenas-192.168.0.254")
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as refresher, test_client.websocket_connect("/rpc") as watcher:
            call(refresher, "start_vm", {"id": 2}, id=3)
            assert [refresher.receive_json()["params"]["ip_pending"], "id" in refresher.receive_json()] == [True, True]
            assert watcher.receive_json()["params"]["ip_pending"] is True
            vm.machines.append({"name": "truenas-192.168.0.253", "state": "poweroff"})
            call(refresher, "refresh_vms", {})
            notification = refresher.receive_json()
            assert refresher.receive_json() == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert watcher.receive_json() == notification
            refresher.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert [item["running"] for item in refresher.receive_json()["result"]] == [True, False]

    assert (notification["params"]["id"], notification["params"]["running"], notification["params"]["ip_pending"]) == (
        2,
        False,
        False,
    )


def test_failed_refresh_keeps_the_states(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    vm = running("truenas-192.168.0.254")
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        vm.error = httpx2.ConnectError("Connection refused")
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "refresh_vms", {})
            assert socket.receive_json()["error"] == {"code": -32000, "message": "Connection refused"}
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert socket.receive_json()["result"][0]["running"] is True


def test_provision_vm_runs_the_playbook_and_streams_the_output_to_every_client(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "172.30.0.13")
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as caller, test_client.websocket_connect("/rpc") as watcher:
            call(caller, "provision_vm", {"id": 1})
            started = caller.receive_json()
            assert (started["method"], started["params"]["provision"]) == ("vm_updated", "running")
            assert caller.receive_json() == {"jsonrpc": "2.0", "result": None, "id": 1}
            call(caller, "provision_vm", {"id": 1}, id=2)
            messages = []
            while True:
                message = caller.receive_json()
                messages.append(message)
                if message.get("method") == "vm_updated":
                    break
            assert watcher.receive_json() == started
            assert [m["params"]["id"] for m in messages if m.get("method") == "provision_output"] == [1] * (
                len(messages) - 2
            )
            error = {"code": -32000, "message": "VM '172.30.0.13' has a running provision"}
            assert [m for m in messages if "id" in m] == [{"jsonrpc": "2.0", "error": error, "id": 2}]
            assert messages[-1]["params"]["provision"] == "done"
            text = "".join(m["params"]["text"] for m in messages if m.get("method") == "provision_output")
            call(caller, "provision_output", {"id": 1}, id=3)
            output = caller.receive_json()["result"]
            assert output == text
            line = "Provisioning 172.30.0.13: 192.168.0.3:/srv/vm-herd/workdir/truenas/172.30.0.13 on /root/work"
            assert line in output
            caller.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 4})
            assert caller.receive_json()["result"][0]["provision"] == "done"


def test_provision_vm_without_ip_or_of_unknown_vm_fails(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.add(Vm(organization_id=1, name="box", ip=None, title="box", workdir="/root/work", provision_output=""))
        session.commit()
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "provision_vm", {"id": 1})
            assert socket.receive_json()["error"] == {"code": -32000, "message": "VM 'box' has no IP"}
            call(socket, "provision_vm", {"id": 99})
            assert socket.receive_json()["error"]["code"] == -32602
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert socket.receive_json()["result"][0]["provision"] is None


def test_provision_output_returns_the_stored_text_and_a_restart_fails_an_interrupted_run(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        vm = session.get_one(Vm, 1)
        vm.provision_state = "running"
        vm.provision_output = "TASK [Mount the work directory]\n"
        session.commit()
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "provision_output", {"id": 1})
            output = socket.receive_json()["result"]
            assert output == "TASK [Mount the work directory]\nvm-herd stopped during this run\n"
            call(socket, "provision_output", {"id": 2})
            assert socket.receive_json()["result"] == ""
            call(socket, "provision_output", {"id": 99})
            assert socket.receive_json()["error"]["code"] == -32602
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert [item["provision"] for item in socket.receive_json()["result"]] == ["failed", None]
