import asyncio
import json
import os
from pathlib import Path
import time
from typing import Any

import httpx2
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from starlette.testclient import TestClient, WebSocketTestSession

from tests.conftest import ANSIBLE, FakeVmHerdFs, FakeVmHerdVm, add_organization, add_vms
from vm_herd.app import create_app
from vm_herd.codeg import Codeg, TabActivity
from vm_herd.jsonrpc import JsonRpcError
from vm_herd.models import Vm
from vm_herd.organizations import LiveConfig
from vm_herd.vm_herd_fs import FallbackJson, MountJson, OverlayJson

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
SHARED_OVERLAY = json.dumps(
    {"individual": None, "shared": {"src": "/home/themylogin/Dev/truenas-skills"}, "fallback": None}
)


def receive(socket: WebSocketTestSession) -> Any:
    # The first poll of a running VM sends codeg_reachable, before or after the socket connects.
    while (message := socket.receive_json()).get("method") == "codeg_reachable":
        pass
    return message


def client(
    database_path: str, statuses: dict[str, list[TabActivity]], fs: FakeVmHerdFs, vm: FakeVmHerdVm
) -> TestClient:
    async def fetch_activity(ip: str) -> list[TabActivity]:
        return statuses.get(ip, [])

    workdir = f"{Path(database_path).parent}/workdir"
    config_path = Path(database_path).parent / "config.yaml"
    config_path.write_text(
        "organizations:\n  truenas:\n    title: TrueNAS\n    type: cattle\n    template: x\n    dst: /x\n"
    )
    return TestClient(
        create_app(
            database_path,
            "/srv/vm-herd",
            workdir,
            fs,
            vm,
            fetch_activity,
            ANSIBLE,
            lambda ip: Codeg(ip, "secret", httpx2.AsyncClient()),
            "mcp-secret",
            "http://192.168.0.3:3082",
            LiveConfig(str(config_path)),
            "/nonexistent/known_hosts",
        )
    )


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


def cattle_mount(src: str | None, overlay: OverlayJson | None = None) -> MountJson:
    return {
        "type": "cattle",
        "src": src,
        "overlay": overlay,
        "fallback": None,
        "dst": "/home/themylogin/Dev/truenas",
        "squash": {"uid": 1000, "gid": 1000},
    }


def call(socket: object, method: str, params: dict[str, object], id: int = 1) -> None:
    socket.send_json({"jsonrpc": "2.0", "method": method, "params": params, "id": id})  # type: ignore[attr-defined]


def response(socket: object) -> Any:
    while "id" not in (message := socket.receive_json()):  # type: ignore[attr-defined]
        pass
    return message


def test_list_vms_returns_rows_in_order_with_busy_and_mounted_state(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 1, "192.168.0.254")
    add_vms(database_path, 2, "192.168.0.198")
    fs = FakeVmHerdFs()
    fs.items = [cattle_mount("/srv/vm-herd/workdir/truenas/192.168.0.254")]
    statuses = {"192.168.0.254": [TabActivity("in_progress", 0)]}
    with client(database_path, statuses, fs, running("truenas-192.168.0.254")) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            receive(socket)
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 1})
            assert receive(socket) == {
                "jsonrpc": "2.0",
                "result": [
                    {
                        "id": 1,
                        "organization_id": 1,
                        "name": "192.168.0.254",
                        "ip": "192.168.0.254",
                        "title": "192.168.0.254",
                        "template": "",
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
                        "template": "",
                        "busy": False,
                        "mounted": False,
                        "running": False,
                        "ip_pending": False,
                        "provision": None,
                    },
                ],
                "id": 1,
            }


def test_list_vms_returns_the_template_of_a_created_vm(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    with client(database_path, {}, FakeVmHerdFs(), with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **CREATE})
            while "id" not in receive(socket):
                pass
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert receive(socket)["result"][0]["template"] == "TrueNAS-25.10"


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
                    "template": "",
                    "busy": False,
                    "mounted": False,
                    "running": False,
                    "ip_pending": False,
                    "provision": None,
                },
            }
            assert receive(renamer) == notification
            assert receive(renamer) == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert receive(watcher) == notification

    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert receive(socket)["result"][0]["title"] == "build box"


def test_rename_of_unknown_vm_is_invalid_params(database_path: str) -> None:
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "rename_vm", {"id": 7, "title": "x"})
            assert receive(socket)["error"]["code"] == -32602


def test_rename_of_pet_vm_is_invalid_params(database_path: str) -> None:
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 1, "192.168.0.254")
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as renamer, test_client.websocket_connect("/rpc") as watcher:
            call(renamer, "rename_vm", {"id": 1, "title": "build box"})
            assert receive(renamer)["error"]["code"] == -32602
            watcher.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            listed = receive(watcher)
            assert (listed["id"], listed["result"][0]["title"]) == (2, "192.168.0.254")


def test_unknown_method(database_path: str) -> None:
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "nope", "id": 1})
            assert receive(socket)["error"]["code"] == -32601


def test_busy_change_reaches_every_client(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    statuses: dict[str, list[TabActivity]] = {}
    with client(database_path, statuses, FakeVmHerdFs(), running("truenas-192.168.0.254")) as test_client:
        with test_client.websocket_connect("/rpc") as first, test_client.websocket_connect("/rpc") as second:
            statuses["192.168.0.254"] = [TabActivity("in_progress", 0)]
            notification = {
                "jsonrpc": "2.0",
                "method": "vm_updated",
                "params": {
                    "id": 1,
                    "organization_id": 1,
                    "name": "192.168.0.254",
                    "ip": "192.168.0.254",
                    "title": "192.168.0.254",
                    "template": "",
                    "busy": True,
                    "mounted": False,
                    "running": True,
                    "ip_pending": False,
                    "provision": None,
                },
            }
            assert receive(first) == notification
            assert receive(second) == notification


def test_list_organizations_orders_by_order_then_id_with_type(database_path: str) -> None:
    add_organization(database_path, *PERSONAL)
    add_organization(database_path, *TRUENAS)
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "list_organizations", "id": 1})
            assert receive(socket)["result"] == [
                {
                    "id": 2,
                    "name": "truenas",
                    "title": "TrueNAS",
                    "type": "cattle",
                    "template": "TrueNAS-*",
                    "active": False,
                    "active_vm_id": None,
                },
                {
                    "id": 1,
                    "name": "personal",
                    "title": "Personal",
                    "type": "pet",
                    "template": "Ubuntu-CLI",
                    "active": False,
                    "active_vm_id": None,
                },
            ]


def selection(socket: object) -> list[tuple[int, bool, int | None]]:
    call(socket, "list_organizations", {}, 9)
    items = response(socket)["result"]
    return [(item["id"], item["active"], item["active_vm_id"]) for item in items]


def test_activate_organization_leaves_only_that_organization_active(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket, test_client.websocket_connect("/rpc") as watcher:
            call(socket, "activate_organization", {"id": 1})
            assert receive(socket) == {"jsonrpc": "2.0", "result": None, "id": 1}
            call(socket, "activate_organization", {"id": 2})
            assert receive(socket) == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert selection(socket) == [(1, False, None), (2, True, None)]
            call(watcher, "list_organizations", {}, 5)
            assert receive(watcher)["id"] == 5


def test_activate_vm_keeps_the_active_vm_of_other_organizations(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    add_vms(database_path, 2, "192.168.0.198")
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket, test_client.websocket_connect("/rpc") as watcher:
            for id in (3, 1, 2):
                call(socket, "activate_vm", {"id": id})
                assert receive(socket) == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert selection(socket) == [(1, False, 2), (2, False, 3)]
            call(watcher, "list_organizations", {}, 5)
            assert receive(watcher)["id"] == 5


def test_get_control_returns_the_url_and_the_busy_state(database_path: str) -> None:
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "get_control", {})
            assert receive(socket) == {
                "jsonrpc": "2.0",
                "result": {"url": "http://192.168.0.3:3082", "busy": False},
                "id": 1,
            }


@pytest.mark.parametrize(("method", "id"), [("activate_organization", 9), ("activate_vm", 99)])
def test_activation_of_an_unknown_id_changes_nothing(database_path: str, method: str, id: int) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "activate_organization", {"id": 1})
            call(socket, "activate_vm", {"id": 1}, 2)
            assert [response(socket)["id"] for _ in range(2)] == [1, 2]
            call(socket, method, {"id": id}, 3)
            assert receive(socket)["error"]["code"] == -32602
            assert selection(socket) == [(1, True, 1)]


def test_deleted_active_vm_leaves_no_active_vm(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "activate_vm", {"id": 2})
            assert response(socket)["result"] is None
            call(socket, "delete_vm", {"id": 2}, 2)
            assert response(socket)["result"] is None
            assert selection(socket) == [(1, False, None)]


def test_selection_stays_after_a_restart(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 2, "192.168.0.198")
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "activate_organization", {"id": 2})
            call(socket, "activate_vm", {"id": 1}, 2)
            assert [response(socket)["id"] for _ in range(2)] == [1, 2]

    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            assert selection(socket) == [(1, False, None), (2, True, 1)]


def test_create_vm_goes_after_the_last_vm_of_its_organization(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    with client(database_path, {}, FakeVmHerdFs(), with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "box", **CREATE})
            assert response(socket)["result"]["name"] == "box"
            call(socket, "create_vm", {"organization_id": 2, "name": "box", **PET_CREATE}, 2)
            assert response(socket)["result"]["name"] == "box"

    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        rows = session.execute(select(Vm.organization_id, Vm.name, Vm.order).order_by(Vm.id)).all()
    assert rows == [(1, "192.168.0.254", 0), (1, "192.168.0.253", 1), (1, "box", 2), (2, "box", 0)]


def test_reorder_organizations_stores_the_order_and_notifies_every_client(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as caller, test_client.websocket_connect("/rpc") as watcher:
            call(caller, "reorder_organizations", {"ids": [2, 1]})
            notification = {"jsonrpc": "2.0", "method": "organizations_reordered", "params": {"ids": [2, 1]}}
            assert receive(caller) == notification
            assert receive(caller) == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert receive(watcher) == notification
            call(caller, "list_organizations", {}, 2)
            assert [item["name"] for item in receive(caller)["result"]] == ["personal", "truenas"]


@pytest.mark.parametrize("ids", [[2], [1, 1], [1, 2, 9]])
def test_reorder_organizations_without_every_id_once_changes_nothing(database_path: str, ids: list[int]) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "reorder_organizations", {"ids": ids})
            assert receive(socket)["error"]["code"] == -32602
            call(socket, "list_organizations", {}, 2)
            assert [item["name"] for item in receive(socket)["result"]] == ["truenas", "personal"]


def test_reorder_vms_stores_the_order_and_notifies_every_client(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.1", "192.168.0.2", "192.168.0.3")
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as caller, test_client.websocket_connect("/rpc") as watcher:
            call(caller, "reorder_vms", {"organization_id": 1, "ids": [3, 1, 2]})
            notification = {
                "jsonrpc": "2.0",
                "method": "vms_reordered",
                "params": {"organization_id": 1, "ids": [3, 1, 2]},
            }
            assert receive(caller) == notification
            assert receive(caller) == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert receive(watcher) == notification
            call(caller, "list_vms", {}, 2)
            assert [item["id"] for item in receive(caller)["result"]] == [3, 1, 2]


@pytest.mark.parametrize(
    "params",
    [
        {"organization_id": 1, "ids": [2]},
        {"organization_id": 1, "ids": [1, 1]},
        {"organization_id": 1, "ids": [1, 2, 3]},
        {"organization_id": 99, "ids": []},
    ],
)
def test_reorder_vms_without_every_vm_of_the_organization_once_changes_nothing(
    database_path: str, params: dict[str, object]
) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 1, "192.168.0.1", "192.168.0.2")
    add_vms(database_path, 2, "192.168.0.3")
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "reorder_vms", params)
            assert receive(socket)["error"]["code"] == -32602
            call(socket, "list_vms", {}, 2)
            assert [item["id"] for item in receive(socket)["result"]] == [1, 3, 2]


def test_create_cattle_vm_starts_it_notifies_every_client_and_sends_no_mount(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    fs = FakeVmHerdFs()
    vm = with_templates()
    created = {
        "id": 1,
        "organization_id": 1,
        "name": "suspicious-cartwright",
        "ip": None,
        "title": "suspicious-cartwright",
        "template": "TrueNAS-25.10",
        "busy": False,
        "mounted": False,
        "running": False,
        "ip_pending": False,
        "provision": None,
    }
    started = created | {"running": True, "ip_pending": True}
    with client(database_path, {}, fs, vm) as test_client:
        with test_client.websocket_connect("/rpc") as creator, test_client.websocket_connect("/rpc") as watcher:
            call(creator, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **CREATE})
            notifications = [
                {"jsonrpc": "2.0", "method": "vm_created", "params": created},
                {"jsonrpc": "2.0", "method": "vm_updated", "params": started},
            ]
            assert [receive(creator) for _ in range(2)] == notifications
            assert receive(creator) == {"jsonrpc": "2.0", "result": started, "id": 1}
            assert [receive(watcher) for _ in range(2)] == notifications
            creator.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert receive(creator)["result"] == [started]

    assert [method for method, _ in vm.calls][:2] == ["create_vm", "start_vm"]
    assert vm.calls[1] == ("start_vm", {"name": "truenas-suspicious-cartwright"})
    assert fs.calls == []
    assert fs.bind_calls == []
    assert os.path.isdir(f"{Path(database_path).parent}/workdir/truenas/suspicious-cartwright")


def test_create_gives_the_work_directory_and_its_parents_to_uid_and_gid(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    with client(database_path, {}, FakeVmHerdFs(), with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **CREATE})
            assert response(socket)["result"]["name"] == "suspicious-cartwright"

    workdir = f"{Path(database_path).parent}/workdir"
    owners = [
        (os.stat(path).st_uid, os.stat(path).st_gid)
        for path in (workdir, f"{workdir}/truenas", f"{workdir}/truenas/suspicious-cartwright")
    ]
    assert owners == [(1000, 1000)] * 3


def test_create_sends_the_request_values_and_the_template_values_to_the_daemon(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    vm = with_templates()
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            params = {"template": "TrueNAS-25.10", "cpus": 2, "memory": 4096, "disks": 3, "disk_size": 32}
            call(socket, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **params})
            assert response(socket)["result"]["running"] is True

    assert vm.calls[:1] == [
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
            error = receive(socket)["error"]
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            vms = receive(socket)["result"]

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
            response = receive(creator)["error"]
            assert (response["code"], response["message"].startswith(message)) == (-32000, True)
            watcher.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert receive(watcher) == {"jsonrpc": "2.0", "result": [], "id": 2}

    assert not os.path.exists(f"{Path(database_path).parent}/workdir/truenas/suspicious-cartwright")


@pytest.mark.parametrize(
    ("overlay", "binds"),
    [
        (
            {
                "individual": {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]},
                "shared": {"src": "/home/themylogin/Dev/truenas-skills"},
            },
            [("/home/themylogin/Dev/truenas-skills", "/srv/vm-herd/workdir/truenas/suspicious-cartwright")],
        ),
        ({"individual": {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]}}, []),
    ],
)
def test_create_binds_the_shared_store_into_the_work_directory(
    database_path: str, overlay: dict[str, object], binds: list[tuple[str, str]]
) -> None:
    stored = {"individual": None, "shared": None, "fallback": None} | overlay
    add_organization(database_path, *TRUENAS, json.dumps(stored))
    fs = FakeVmHerdFs()
    vm = with_templates()
    with client(database_path, {}, fs, vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **CREATE})
            assert response(socket)["result"]["running"] is True

    assert fs.bind_calls == binds
    assert fs.calls == []
    assert [method for method, _ in vm.calls][:2] == ["create_vm", "start_vm"]


def test_failed_bind_leaves_nothing_and_sends_no_machine_creation(database_path: str) -> None:
    add_organization(database_path, *TRUENAS, SHARED_OVERLAY)
    fs = FakeVmHerdFs()
    fs.bind_error = JsonRpcError(".claude: is a symlink")
    vm = with_templates()
    with client(database_path, {}, fs, vm) as test_client:
        with test_client.websocket_connect("/rpc") as creator, test_client.websocket_connect("/rpc") as watcher:
            call(creator, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **CREATE})
            assert receive(creator)["error"] == {"code": -32000, "message": ".claude: is a symlink"}
            watcher.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert receive(watcher) == {"jsonrpc": "2.0", "result": [], "id": 2}

    assert [method for method, _ in vm.calls] == []
    assert not os.path.exists(f"{Path(database_path).parent}/workdir/truenas/suspicious-cartwright")


def test_failed_machine_creation_unbinds_the_work_directory_and_removes_it(database_path: str) -> None:
    add_organization(database_path, *TRUENAS, SHARED_OVERLAY)
    fs = FakeVmHerdFs()
    vm = with_templates()
    vm.create_error = JsonRpcError("name: taken")
    with client(database_path, {}, fs, vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **CREATE})
            assert response(socket)["error"] == {"code": -32000, "message": "name: taken"}

    assert fs.unbinds == ["/srv/vm-herd/workdir/truenas/suspicious-cartwright"]
    assert not os.path.exists(f"{Path(database_path).parent}/workdir/truenas/suspicious-cartwright")


def test_failed_unbind_after_a_failed_machine_creation_keeps_the_directory(database_path: str) -> None:
    add_organization(database_path, *TRUENAS, SHARED_OVERLAY)
    fs = FakeVmHerdFs()
    fs.unbind_error = JsonRpcError("unbind: EINVAL")
    vm = with_templates()
    vm.create_error = JsonRpcError("name: taken")
    with client(database_path, {}, fs, vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **CREATE})
            assert response(socket)["error"] == {"code": -32000, "message": "name: taken"}
            call(socket, "list_vms", {}, 2)
            assert response(socket)["result"] == []

    assert os.path.isdir(f"{Path(database_path).parent}/workdir/truenas/suspicious-cartwright")


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (JsonRpcError("VBoxManage: error"), "VBoxManage: error"),
        (httpx2.ConnectError("Connection refused"), "Connection refused"),
    ],
)
def test_failed_start_after_creation_keeps_the_vm_stopped(database_path: str, error: Exception, message: str) -> None:
    add_organization(database_path, *TRUENAS)
    vm = with_templates()
    vm.start_error = error
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **CREATE})
            assert receive(socket)["method"] == "vm_created"
            assert receive(socket)["error"] == {"code": -32000, "message": message}
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            vms = receive(socket)["result"]

    assert [(item["name"], item["running"], item["ip_pending"]) for item in vms] == [
        ("suspicious-cartwright", False, False)
    ]
    assert os.path.isdir(f"{Path(database_path).parent}/workdir/truenas/suspicious-cartwright")


def test_list_templates_returns_the_matching_templates_with_their_defaults(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    with client(database_path, {}, FakeVmHerdFs(), with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "list_templates", {"organization_id": 1})
            assert receive(socket)["result"] == [
                {"name": "TrueNAS-25.04", "cpus": 2, "memory": 4096, "disks": 2, "disk_size": 8},
                {"name": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16},
            ]


def test_list_templates_of_unknown_organization_is_invalid_params(database_path: str) -> None:
    with client(database_path, {}, FakeVmHerdFs(), with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "list_templates", {"organization_id": 9})
            assert receive(socket)["error"]["code"] == -32602


def test_list_templates_with_the_daemon_down_fails(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    vm = FakeVmHerdVm()
    vm.error = httpx2.ConnectError("Connection refused")
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "list_templates", {"organization_id": 1})
            assert receive(socket)["error"] == {"code": -32000, "message": "Connection refused"}


def test_create_pet_vm_mounts_its_directory_at_dst_with_the_name(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    fs = FakeVmHerdFs()
    with client(database_path, {}, fs, with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 2, "name": "workstation", **PET_CREATE})
            assert response(socket)["result"]["name"] == "workstation"

    assert fs.calls == [("pet", "/srv/vm-herd/workdir/personal/workstation", "/home/themylogin/Dev/workstation")]
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        assert session.scalar(select(Vm.workdir)) == "/srv/work"


def test_create_pet_vm_binds_the_shared_store_and_mounts_without_overlay(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    overlay = {"individual": None, "shared": {"src": "/home/themylogin/Dev/personal-skills"}, "fallback": None}
    add_organization(database_path, *PERSONAL, json.dumps(overlay))
    fs = FakeVmHerdFs()
    vm = with_templates()
    with client(database_path, {}, fs, vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 2, "name": "workstation", **PET_CREATE})
            assert response(socket)["result"]["running"] is True

    assert fs.bind_calls == [("/home/themylogin/Dev/personal-skills", "/srv/vm-herd/workdir/personal/workstation")]
    assert fs.calls == [("pet", "/srv/vm-herd/workdir/personal/workstation", "/home/themylogin/Dev/workstation")]
    assert fs.overlays == [None]
    assert fs.fallbacks == [None]
    assert [method for method, _ in vm.calls][:2] == ["create_vm", "start_vm"]


def test_failed_pet_mount_keeps_the_vm_and_reports_the_daemon_error(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    fs = FakeVmHerdFs()
    fs.error = JsonRpcError("dst: not a directory")
    vm = with_templates()
    with client(database_path, {}, fs, vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 2, "name": "workstation", **PET_CREATE})
            assert receive(socket)["method"] == "vm_created"
            assert receive(socket)["error"] == {"code": -32000, "message": "dst: not a directory"}
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            vms = receive(socket)["result"]

    assert [(item["name"], item["mounted"], item["running"]) for item in vms] == [("workstation", False, False)]
    assert os.path.isdir(f"{Path(database_path).parent}/workdir/personal/workstation")
    assert "start_vm" not in [method for method, _ in vm.calls]


def test_daemon_down_on_pet_creation_names_the_connection_failure(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    fs = FakeVmHerdFs()
    fs.error = httpx2.ConnectError("Connection refused")
    with client(database_path, {}, fs, with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 2, "name": "workstation", **PET_CREATE})
            receive(socket)
            assert receive(socket)["error"] == {"code": -32000, "message": "Connection refused"}


def test_create_vm_in_unknown_organization_is_invalid_params(database_path: str) -> None:
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 9, "name": "x", **CREATE})
            assert receive(socket)["error"]["code"] == -32602


def test_duplicate_name_creates_nothing(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    with client(database_path, {}, FakeVmHerdFs(), with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "192.168.0.254", **CREATE})
            error = receive(socket)["error"]
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            vms = receive(socket)["result"]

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
            assert "result" in response(socket)
            call(socket, "create_vm", {"organization_id": 2, "name": "box", **(CREATE | {"template": "Other"})}, id=2)
            assert "result" in response(socket)


def test_invalid_names_are_invalid_params(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            for name in ["", "a/b", ".", "..", "a\0b"]:
                call(socket, "create_vm", {"organization_id": 1, "name": name, **CREATE})
                assert receive(socket)["error"]["code"] == -32602, name


def test_existing_directory_blocks_the_name_and_leaves_no_row(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    os.makedirs(f"{Path(database_path).parent}/workdir/truenas/suspicious-cartwright")
    with client(database_path, {}, FakeVmHerdFs(), with_templates()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright", **CREATE})
            error = receive(socket)["error"]
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            vms = receive(socket)["result"]

    assert error["code"] == -32000
    assert "suspicious-cartwright" in error["message"]
    assert vms == []


def test_mount_marks_the_vm_and_unmarks_the_previous_one(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    fs = FakeVmHerdFs()
    fs.items = [cattle_mount("/srv/vm-herd/workdir/truenas/192.168.0.254")]
    with client(database_path, {}, fs, FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as mounter, test_client.websocket_connect("/rpc") as watcher:
            call(mounter, "mount_vm", {"id": 2})
            messages = [receive(mounter) for _ in range(3)]
            assert [(m["method"], m["params"]["id"], m["params"]["mounted"]) for m in messages[:2]] == [
                ("vm_updated", 1, False),
                ("vm_updated", 2, True),
            ]
            assert messages[2] == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert [receive(watcher)["params"]["id"] for _ in range(2)] == [1, 2]
            mounter.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert [vm["mounted"] for vm in receive(mounter)["result"]] == [False, True]

    assert fs.calls == [("cattle", "/srv/vm-herd/workdir/truenas/192.168.0.253", "/home/themylogin/Dev/truenas")]
    assert fs.overlays == [None]
    assert fs.fallbacks == [None]


@pytest.mark.parametrize(
    ("overlay", "sent", "sent_fallback"),
    [
        (
            {
                "individual": {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]},
                "shared": {"src": "/home/themylogin/Dev/truenas-skills"},
                "fallback": None,
            },
            {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]},
            None,
        ),
        (
            {"individual": None, "shared": {"src": "/home/themylogin/Dev/truenas-skills"}, "fallback": None},
            None,
            None,
        ),
        (
            {
                "individual": {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]},
                "shared": None,
                "fallback": {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"},
            },
            {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]},
            {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"},
        ),
        (
            {"individual": None, "shared": None, "fallback": {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"}},
            None,
            {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"},
        ),
    ],
)
def test_mount_sends_the_individual_overlay_and_the_fallback_of_the_organization(
    database_path: str, overlay: dict[str, object], sent: OverlayJson | None, sent_fallback: FallbackJson | None
) -> None:
    add_organization(database_path, *TRUENAS, json.dumps(overlay))
    add_vms(database_path, 1, "192.168.0.254")
    fs = FakeVmHerdFs()
    with client(database_path, {}, fs, FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "mount_vm", {"id": 1})
            assert response(socket)["result"] is None

    assert fs.calls == [("cattle", "/srv/vm-herd/workdir/truenas/192.168.0.254", "/home/themylogin/Dev/truenas")]
    assert fs.overlays == [sent]
    assert fs.fallbacks == [sent_fallback]
    assert fs.bind_calls == []


def test_mount_with_a_missing_fallback_store_reports_the_daemon_error(database_path: str) -> None:
    overlay = {"individual": None, "shared": None, "fallback": {"src": "/home/themylogin/Dev/.vm-herd/gone"}}
    add_organization(database_path, *TRUENAS, json.dumps(overlay))
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    fs = FakeVmHerdFs()
    fs.items = [cattle_mount("/srv/vm-herd/workdir/truenas/192.168.0.254")]
    with client(database_path, {}, fs, FakeVmHerdVm()) as test_client:
        fs.error = JsonRpcError("fallback.src: /home/themylogin/Dev/.vm-herd/gone: not a directory", -32602)
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "mount_vm", {"id": 2})
            assert receive(socket)["error"] == {
                "code": -32000,
                "message": "fallback.src: /home/themylogin/Dev/.vm-herd/gone: not a directory",
            }
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert [vm["mounted"] for vm in receive(socket)["result"]] == [True, False]


def test_failed_mount_reports_the_daemon_error_and_keeps_the_state(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    fs = FakeVmHerdFs()
    fs.items = [cattle_mount("/srv/vm-herd/workdir/truenas/192.168.0.254")]
    with client(database_path, {}, fs, FakeVmHerdVm()) as test_client:
        fs.error = JsonRpcError("foreign mount at /home/themylogin/Dev/truenas")
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "mount_vm", {"id": 2})
            assert receive(socket)["error"] == {
                "code": -32000,
                "message": "foreign mount at /home/themylogin/Dev/truenas",
            }
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert [vm["mounted"] for vm in receive(socket)["result"]] == [True, False]


def test_mount_of_a_pet_or_unknown_vm_is_invalid_params(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 2, "192.168.0.198")
    fs = FakeVmHerdFs()
    with client(database_path, {}, fs, FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "mount_vm", {"id": 1})
            assert receive(socket)["error"]["code"] == -32602
            call(socket, "mount_vm", {"id": 7})
            assert receive(socket)["error"]["code"] == -32602

    assert fs.calls == []


def test_start_marks_the_vm_running_and_notifies_every_client(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    vm = FakeVmHerdVm()
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as starter, test_client.websocket_connect("/rpc") as watcher:
            call(starter, "start_vm", {"id": 1})
            notification = receive(starter)
            assert receive(starter) == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert receive(watcher) == notification
            starter.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            item = receive(starter)["result"][0]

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
            assert receive(socket)["error"] == {
                "code": -32000,
                "message": "name: unknown machine 'truenas-192.168.0.254'",
            }
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            item = receive(socket)["result"][0]

    assert (item["running"], item["ip_pending"]) == (False, False)


def test_stop_marks_the_vm_stopped_and_not_busy(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    vm = running("truenas-192.168.0.254")
    statuses: dict[str, list[TabActivity]] = {"192.168.0.254": [TabActivity("in_progress", 0)]}
    with client(database_path, statuses, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            assert receive(socket)["params"]["busy"] is True
            call(socket, "start_vm", {"id": 1}, id=3)
            assert receive(socket)["params"]["ip_pending"] is True
            receive(socket)
            call(socket, "stop_vm", {"id": 1})
            notification = receive(socket)
            assert receive(socket) == {"jsonrpc": "2.0", "result": None, "id": 1}
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            item = receive(socket)["result"][0]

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
            assert receive(socket)["error"] == {"code": -32000, "message": "VBoxManage: error"}
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert receive(socket)["result"][0]["running"] is True


def test_start_or_stop_of_unknown_vm_is_invalid_params(database_path: str) -> None:
    vm = FakeVmHerdVm()
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "start_vm", {"id": 7})
            assert receive(socket)["error"]["code"] == -32602
            call(socket, "stop_vm", {"id": 7})
            assert receive(socket)["error"]["code"] == -32602

    assert vm.calls == []


def test_refresh_notifies_changed_vms_only_and_clears_their_pending_ip(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    vm = running("truenas-192.168.0.254")
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as refresher, test_client.websocket_connect("/rpc") as watcher:
            call(refresher, "start_vm", {"id": 2}, id=3)
            assert [receive(refresher)["params"]["ip_pending"], "id" in receive(refresher)] == [True, True]
            assert receive(watcher)["params"]["ip_pending"] is True
            vm.machines.append({"name": "truenas-192.168.0.253", "state": "poweroff"})
            call(refresher, "refresh_vms", {})
            notification = receive(refresher)
            assert receive(refresher) == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert receive(watcher) == notification
            refresher.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert [item["running"] for item in receive(refresher)["result"]] == [True, False]

    assert (notification["params"]["id"], notification["params"]["running"], notification["params"]["ip_pending"]) == (
        2,
        False,
        False,
    )


def test_list_vms_rereads_the_states_after_five_minutes(database_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    vm = running("truenas-192.168.0.254")
    started = time.monotonic()
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            vm.machines = [{"name": "truenas-192.168.0.254", "state": "poweroff"}]
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 1})
            assert receive(socket)["result"][0]["running"] is True
            monkeypatch.setattr("vm_herd.machines.monotonic", lambda: started + 301)
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            notification = receive(socket)
            assert receive(socket)["result"][0]["running"] is False

    assert (notification["method"], notification["params"]["id"], notification["params"]["running"]) == (
        "vm_updated",
        1,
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
            assert receive(socket)["error"] == {"code": -32000, "message": "Connection refused"}
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert receive(socket)["result"][0]["running"] is True


def test_provision_vm_runs_the_playbook_and_streams_the_output_to_every_client(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "172.30.0.13")
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as caller, test_client.websocket_connect("/rpc") as watcher:
            call(caller, "provision_vm", {"id": 1})
            started = receive(caller)
            assert (started["method"], started["params"]["provision"]) == ("vm_updated", "running")
            assert receive(caller) == {"jsonrpc": "2.0", "result": None, "id": 1}
            call(caller, "provision_vm", {"id": 1}, id=2)
            messages = []
            while True:
                message = receive(caller)
                messages.append(message)
                if message.get("method") == "vm_updated":
                    break
            assert receive(watcher) == started
            assert [m["params"]["id"] for m in messages if m.get("method") == "provision_output"] == [1] * (
                len(messages) - 2
            )
            error = {"code": -32000, "message": "VM '172.30.0.13' has a running provision"}
            assert [m for m in messages if "id" in m] == [{"jsonrpc": "2.0", "error": error, "id": 2}]
            assert messages[-1]["params"]["provision"] == "done"
            text = "".join(m["params"]["text"] for m in messages if m.get("method") == "provision_output")
            call(caller, "provision_output", {"id": 1}, id=3)
            output = receive(caller)["result"]
            assert output == text
            line = "Provisioning 172.30.0.13: 192.168.0.3:/srv/vm-herd/workdir/truenas/172.30.0.13 on /root/work"
            assert line in output
            caller.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 4})
            assert receive(caller)["result"][0]["provision"] == "done"


def test_provision_vm_without_ip_or_of_unknown_vm_fails(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.add(
            Vm(
                organization_id=1,
                name="box",
                ip=None,
                title="box",
                template="",
                order=0,
                workdir="/root/work",
                provision_output="",
            )
        )
        session.commit()
    with client(database_path, {}, FakeVmHerdFs(), FakeVmHerdVm()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "provision_vm", {"id": 1})
            assert receive(socket)["error"] == {"code": -32000, "message": "VM 'box' has no IP"}
            call(socket, "provision_vm", {"id": 99})
            assert receive(socket)["error"]["code"] == -32602
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert receive(socket)["result"][0]["provision"] is None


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
            output = receive(socket)["result"]
            assert output == "TASK [Mount the work directory]\nvm-herd stopped during this run\n"
            call(socket, "provision_output", {"id": 2})
            assert receive(socket)["result"] == ""
            call(socket, "provision_output", {"id": 99})
            assert receive(socket)["error"]["code"] == -32602
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert [item["provision"] for item in receive(socket)["result"]] == ["failed", None]


def make_workdir(database_path: str, organization: str, name: str) -> str:
    directory = f"{Path(database_path).parent}/workdir/{organization}/{name}"
    os.makedirs(directory)
    Path(f"{directory}/notes.txt").write_text("keep?")
    return directory


def test_delete_cattle_vm_destroys_the_machine_removes_the_directory_and_notifies_every_client(
    database_path: str,
) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    directory = make_workdir(database_path, "truenas", "192.168.0.254")
    fs = FakeVmHerdFs()
    vm = running("truenas-192.168.0.254")
    with client(database_path, {}, fs, vm) as test_client:
        with test_client.websocket_connect("/rpc") as deleter, test_client.websocket_connect("/rpc") as watcher:
            call(deleter, "delete_vm", {"id": 1})
            messages = [receive(deleter) for _ in range(3)]
            assert (messages[0]["method"], messages[0]["params"]["running"]) == ("vm_updated", False)
            assert messages[1:] == [
                {"jsonrpc": "2.0", "method": "vm_deleted", "params": {"id": 1}},
                {"jsonrpc": "2.0", "result": None, "id": 1},
            ]
            assert [receive(watcher)["method"] for _ in range(2)] == ["vm_updated", "vm_deleted"]
            deleter.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert receive(deleter)["result"] == []

    assert vm.calls == [("destroy_vm", {"name": "truenas-192.168.0.254"})]
    assert fs.umounts == []
    assert not os.path.exists(directory)


@pytest.mark.parametrize(
    "overlay",
    [
        None,
        {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]},
    ],
)
def test_delete_of_the_mounted_cattle_vm_unmounts_dst(database_path: str, overlay: OverlayJson | None) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    fs = FakeVmHerdFs()
    fs.items = [cattle_mount("/srv/vm-herd/workdir/truenas/192.168.0.254", overlay)]
    with client(database_path, {}, fs, running("truenas-192.168.0.254")) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 1})
            messages = [receive(socket) for _ in range(4)]

    assert [(m["method"], m["params"]["mounted"]) for m in messages[:2]] == [
        ("vm_updated", True),
        ("vm_updated", False),
    ]
    assert messages[3] == {"jsonrpc": "2.0", "result": None, "id": 1}
    assert fs.umounts == ["/home/themylogin/Dev/truenas"]
    assert fs.calls == []


@pytest.mark.parametrize("src", ["/srv/vm-herd/workdir/truenas/192.168.0.253", None])
def test_delete_sends_no_umount_when_the_daemon_does_not_show_the_vm(database_path: str, src: str | None) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    fs = FakeVmHerdFs()
    fs.items = [cattle_mount(src)]
    with client(database_path, {}, fs, running("truenas-192.168.0.254")) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 1})
            assert response(socket)["result"] is None
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            remaining = receive(socket)["result"]

    assert fs.umounts == []
    assert [(item["name"], item["mounted"]) for item in remaining] == [("192.168.0.253", src is not None)]


def test_delete_of_a_mounted_pet_unmounts_and_keeps_the_directory(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 2, "workstation")
    directory = make_workdir(database_path, "personal", "workstation")
    fs = FakeVmHerdFs()
    fs.items = [
        {
            "type": "pet",
            "src": "/srv/vm-herd/workdir/personal/workstation",
            "overlay": None,
            "fallback": None,
            "dst": "/home/themylogin/Dev/workstation",
            "squash": {"uid": 1000, "gid": 1000},
        }
    ]
    vm = running("personal-workstation")
    with client(database_path, {}, fs, vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 1})
            assert response(socket)["result"] is None
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert receive(socket)["result"] == []

    assert vm.calls == [("destroy_vm", {"name": "personal-workstation"})]
    assert fs.calls == []
    assert fs.umounts == ["/home/themylogin/Dev/workstation"]
    assert Path(f"{directory}/notes.txt").read_text() == "keep?"


def test_delete_of_an_unknown_vm_succeeds(database_path: str) -> None:
    vm = FakeVmHerdVm()
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 99})
            assert receive(socket) == {"jsonrpc": "2.0", "result": None, "id": 1}

    assert vm.calls == []


@pytest.mark.parametrize(
    ("error", "message"),
    [
        (JsonRpcError("VBoxManage: error"), "VBoxManage: error"),
        (httpx2.ConnectError("Connection refused"), "Connection refused"),
    ],
)
def test_failed_destroy_keeps_everything_and_notifies_nobody(
    database_path: str, error: Exception, message: str
) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    directory = make_workdir(database_path, "truenas", "192.168.0.254")
    fs = FakeVmHerdFs()
    fs.items = [cattle_mount("/srv/vm-herd/workdir/truenas/192.168.0.254")]
    vm = running("truenas-192.168.0.254")
    with client(database_path, {}, fs, vm) as test_client:
        vm.error = error
        with test_client.websocket_connect("/rpc") as deleter, test_client.websocket_connect("/rpc") as watcher:
            call(deleter, "delete_vm", {"id": 1})
            assert receive(deleter)["error"] == {"code": -32000, "message": message}
            watcher.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            vms = receive(watcher)["result"]

    assert [(item["name"], item["running"], item["mounted"]) for item in vms] == [("192.168.0.254", True, True)]
    assert fs.calls == []
    assert fs.umounts == []
    assert os.path.isdir(directory)


def test_failed_umount_keeps_the_vm_and_the_next_delete_finishes(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    directory = make_workdir(database_path, "truenas", "192.168.0.254")
    fs = FakeVmHerdFs()
    fs.items = [cattle_mount("/srv/vm-herd/workdir/truenas/192.168.0.254")]
    fs.umount_error = JsonRpcError("unmount /home/themylogin/Dev/truenas: EBUSY")
    vm = running("truenas-192.168.0.254")
    with client(database_path, {}, fs, vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 1})
            error = {"code": -32000, "message": "unmount /home/themylogin/Dev/truenas: EBUSY"}
            assert response(socket)["error"] == error
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert [(item["running"], item["mounted"]) for item in receive(socket)["result"]] == [(False, True)]
            assert os.path.isdir(directory)

            fs.umount_error = None
            call(socket, "delete_vm", {"id": 1}, id=3)
            assert response(socket) == {"jsonrpc": "2.0", "result": None, "id": 3}
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 4})
            assert receive(socket)["result"] == []

    assert vm.calls == [("destroy_vm", {"name": "truenas-192.168.0.254"})] * 2
    assert vm.machines == []
    assert fs.umounts == ["/home/themylogin/Dev/truenas"]
    assert not os.path.exists(directory)


@pytest.mark.parametrize("overlay", [SHARED_OVERLAY, None])
def test_delete_of_a_bound_cattle_vm_unbinds_before_it_removes_the_directory(
    database_path: str, overlay: str | None
) -> None:
    add_organization(database_path, *TRUENAS, overlay)
    add_vms(database_path, 1, "192.168.0.254")
    directory = make_workdir(database_path, "truenas", "192.168.0.254")
    directory_at_unbind: list[bool] = []

    class Fs(FakeVmHerdFs):
        async def unbind(self, dst: str) -> None:
            directory_at_unbind.append(await asyncio.to_thread(os.path.isdir, directory))
            await super().unbind(dst)

    fs = Fs()
    fs.binds_list = [
        {"src": "/home/themylogin/Dev/truenas-skills", "dst": "/srv/vm-herd/workdir/truenas/other"},
        {"src": "/home/themylogin/Dev/truenas-skills", "dst": "/srv/vm-herd/workdir/truenas/192.168.0.254"},
    ]
    with client(database_path, {}, fs, running("truenas-192.168.0.254")) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 1})
            assert response(socket)["result"] is None

    assert fs.unbinds == ["/srv/vm-herd/workdir/truenas/192.168.0.254"]
    assert directory_at_unbind == [True]
    assert not os.path.exists(directory)


def test_delete_sends_no_unbind_for_the_bind_of_another_vm(database_path: str) -> None:
    add_organization(database_path, *TRUENAS, SHARED_OVERLAY)
    add_vms(database_path, 1, "192.168.0.254")
    make_workdir(database_path, "truenas", "192.168.0.254")
    fs = FakeVmHerdFs()
    fs.binds_list = [{"src": "/home/themylogin/Dev/truenas-skills", "dst": "/srv/vm-herd/workdir/truenas/other"}]
    with client(database_path, {}, fs, running("truenas-192.168.0.254")) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 1})
            assert response(socket)["result"] is None

    assert fs.unbinds == []


@pytest.mark.parametrize("failing", ["binds_error", "unbind_error"])
def test_failed_unbind_step_keeps_the_vm_and_the_directory_and_the_next_delete_finishes(
    database_path: str, failing: str
) -> None:
    add_organization(database_path, *TRUENAS, SHARED_OVERLAY)
    add_vms(database_path, 1, "192.168.0.254")
    directory = make_workdir(database_path, "truenas", "192.168.0.254")
    fs = FakeVmHerdFs()
    fs.binds_list = [
        {"src": "/home/themylogin/Dev/truenas-skills", "dst": "/srv/vm-herd/workdir/truenas/192.168.0.254"}
    ]
    setattr(fs, failing, JsonRpcError("unbind: EINVAL"))
    with client(database_path, {}, fs, running("truenas-192.168.0.254")) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 1})
            assert response(socket)["error"] == {"code": -32000, "message": "unbind: EINVAL"}
            call(socket, "list_vms", {}, 2)
            assert [item["id"] for item in response(socket)["result"]] == [1]
            assert os.path.isdir(directory)

            setattr(fs, failing, None)
            call(socket, "delete_vm", {"id": 1}, 3)
            assert response(socket) == {"jsonrpc": "2.0", "result": None, "id": 3}

    assert fs.unbinds == ["/srv/vm-herd/workdir/truenas/192.168.0.254"]
    assert not os.path.exists(directory)


def test_delete_of_a_bound_pet_unmounts_unbinds_and_keeps_the_directory(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 2, "workstation")
    directory = make_workdir(database_path, "personal", "workstation")
    fs = FakeVmHerdFs()
    fs.items = [
        {
            "type": "pet",
            "src": "/srv/vm-herd/workdir/personal/workstation",
            "overlay": None,
            "fallback": None,
            "dst": "/home/themylogin/Dev/workstation",
            "squash": {"uid": 1000, "gid": 1000},
        }
    ]
    fs.binds_list = [
        {"src": "/home/themylogin/Dev/personal-skills", "dst": "/srv/vm-herd/workdir/personal/workstation"}
    ]
    with client(database_path, {}, fs, running("personal-workstation")) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 1})
            assert response(socket)["result"] is None

    assert fs.umounts == ["/home/themylogin/Dev/workstation"]
    assert fs.unbinds == ["/srv/vm-herd/workdir/personal/workstation"]
    assert os.path.isdir(directory)


def test_pet_delete_without_a_bind_sends_no_unbind(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 2, "workstation")
    fs = FakeVmHerdFs()
    with client(database_path, {}, fs, running("personal-workstation")) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 1})
            assert response(socket)["result"] is None

    assert fs.unbinds == []


def test_failed_unbind_of_a_pet_keeps_the_vm(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    add_vms(database_path, 2, "workstation")
    fs = FakeVmHerdFs()
    fs.binds_list = [
        {"src": "/home/themylogin/Dev/personal-skills", "dst": "/srv/vm-herd/workdir/personal/workstation"}
    ]
    fs.unbind_error = JsonRpcError("unbind: EINVAL")
    with client(database_path, {}, fs, running("personal-workstation")) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 1})
            assert response(socket)["error"] == {"code": -32000, "message": "unbind: EINVAL"}
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert [item["name"] for item in response(socket)["result"]] == ["workstation"]


def test_delete_without_a_work_directory_succeeds(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    with client(database_path, {}, FakeVmHerdFs(), running("truenas-192.168.0.254")) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 1})
            assert response(socket)["result"] is None


def test_delete_removes_files_that_root_owns_in_the_work_directory(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    directory = make_workdir(database_path, "truenas", "192.168.0.254")
    os.makedirs(f"{directory}/middleware/src")
    Path(f"{directory}/middleware/src/main.py").write_text("")
    for path in (f"{directory}/middleware", f"{directory}/middleware/src", f"{directory}/middleware/src/main.py"):
        os.chown(path, 0, 0)
        os.chmod(path, 0o755)
    with client(database_path, {}, FakeVmHerdFs(), running("truenas-192.168.0.254")) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "delete_vm", {"id": 1})
            assert response(socket)["result"] is None

    assert not os.path.exists(directory)


class ProvisionWatchingVm(FakeVmHerdVm):
    def __init__(self) -> None:
        super().__init__()
        self.provisions_at_destroy: list[int] = []

    async def destroy_vm(self, name: str) -> None:
        provisions = [
            task
            for task in asyncio.all_tasks()
            if getattr(task.get_coro(), "cr_code").co_filename.endswith("provision.py")
        ]
        self.provisions_at_destroy.append(len(provisions))
        await super().destroy_vm(name)


def test_delete_ends_an_active_provision_run_before_the_machine_is_destroyed(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "172.30.0.13")
    vm = ProvisionWatchingVm()
    vm.machines = [{"name": "truenas-172.30.0.13", "state": "running"}]
    with client(database_path, {}, FakeVmHerdFs(), vm) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "provision_vm", {"id": 1})
            assert response(socket)["result"] is None
            call(socket, "delete_vm", {"id": 1}, id=2)
            assert response(socket) == {"jsonrpc": "2.0", "result": None, "id": 2}
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 3})
            assert response(socket)["result"] == []

    assert vm.provisions_at_destroy == [0]
