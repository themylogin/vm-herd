import os
from pathlib import Path

import httpx2
from starlette.testclient import TestClient

from tests.conftest import FakeVmHerdFs, add_organization, add_vms
from vm_herd.app import create_app
from vm_herd.codeg import ConversationStatus
from vm_herd.vm_herd_fs import VmHerdFsError

TRUENAS = ("truenas", "TrueNAS", 0, "cattle", "/home/themylogin/Dev/truenas")
PERSONAL = ("personal", "Personal", 1, "pet", "/home/themylogin/Dev/%s")


def client(database_path: str, statuses: dict[str, list[ConversationStatus]], fs: FakeVmHerdFs) -> TestClient:
    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        return statuses.get(ip, [])

    workdir = f"{Path(database_path).parent}/workdir"
    return TestClient(create_app(database_path, "/srv/vm-herd", workdir, fs, fetch_statuses))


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
    with client(database_path, {"192.168.0.254": ["in_progress"]}, fs) as test_client:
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
                    },
                    {
                        "id": 2,
                        "organization_id": 2,
                        "name": "192.168.0.198",
                        "ip": "192.168.0.198",
                        "title": "192.168.0.198",
                        "busy": False,
                        "mounted": False,
                    },
                ],
                "id": 1,
            }


def test_rename_stores_title_and_notifies_every_client(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    with client(database_path, {}, FakeVmHerdFs()) as test_client:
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
                },
            }
            assert renamer.receive_json() == notification
            assert renamer.receive_json() == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert watcher.receive_json() == notification

    with client(database_path, {}, FakeVmHerdFs()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert socket.receive_json()["result"][0]["title"] == "build box"


def test_rename_of_unknown_vm_is_invalid_params(database_path: str) -> None:
    with client(database_path, {}, FakeVmHerdFs()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "rename_vm", {"id": 7, "title": "x"})
            assert socket.receive_json()["error"]["code"] == -32602


def test_unknown_method(database_path: str) -> None:
    with client(database_path, {}, FakeVmHerdFs()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "nope", "id": 1})
            assert socket.receive_json()["error"]["code"] == -32601


def test_busy_change_reaches_every_client(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    statuses: dict[str, list[ConversationStatus]] = {}
    with client(database_path, statuses, FakeVmHerdFs()) as test_client:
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
                },
            }
            assert first.receive_json() == notification
            assert second.receive_json() == notification


def test_list_organizations_orders_by_order_then_id_with_type(database_path: str) -> None:
    add_organization(database_path, *PERSONAL)
    add_organization(database_path, *TRUENAS)
    with client(database_path, {}, FakeVmHerdFs()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "list_organizations", "id": 1})
            assert socket.receive_json()["result"] == [
                {"id": 2, "name": "truenas", "title": "TrueNAS", "type": "cattle"},
                {"id": 1, "name": "personal", "title": "Personal", "type": "pet"},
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
    }
    with client(database_path, {}, fs) as test_client:
        with test_client.websocket_connect("/rpc") as creator, test_client.websocket_connect("/rpc") as watcher:
            call(creator, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright"})
            notification = {"jsonrpc": "2.0", "method": "vm_created", "params": item}
            assert creator.receive_json() == notification
            assert creator.receive_json() == {"jsonrpc": "2.0", "result": item, "id": 1}
            assert watcher.receive_json() == notification
            socket = creator
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert socket.receive_json()["result"] == [item]

    assert fs.calls == []
    assert os.path.isdir(f"{Path(database_path).parent}/workdir/truenas/suspicious-cartwright")


def test_create_pet_vm_mounts_its_directory_at_dst_with_the_name(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    fs = FakeVmHerdFs()
    with client(database_path, {}, fs) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 2, "name": "workstation"})
            socket.receive_json()
            assert socket.receive_json()["result"]["name"] == "workstation"

    assert fs.calls == [("pet", "/srv/vm-herd/workdir/personal/workstation", "/home/themylogin/Dev/workstation")]


def test_failed_pet_mount_keeps_the_vm_and_reports_the_daemon_error(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, *PERSONAL)
    fs = FakeVmHerdFs()
    fs.error = VmHerdFsError("dst: not a directory")
    with client(database_path, {}, fs) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 2, "name": "workstation"})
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
    with client(database_path, {}, fs) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 2, "name": "workstation"})
            socket.receive_json()
            assert socket.receive_json()["error"] == {"code": -32000, "message": "Connection refused"}


def test_create_vm_in_unknown_organization_is_invalid_params(database_path: str) -> None:
    with client(database_path, {}, FakeVmHerdFs()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 9, "name": "x"})
            assert socket.receive_json()["error"]["code"] == -32602


def test_duplicate_name_creates_nothing(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_vms(database_path, 1, "192.168.0.254")
    with client(database_path, {}, FakeVmHerdFs()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "192.168.0.254"})
            error = socket.receive_json()["error"]
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            vms = socket.receive_json()["result"]

    assert error["code"] == -32602
    assert "192.168.0.254" in error["message"]
    assert len(vms) == 1
    assert not os.path.exists(f"{Path(database_path).parent}/workdir")


def test_same_name_in_two_organizations_is_allowed(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    add_organization(database_path, "other", "Other", 1, "cattle", "/home/themylogin/Dev/other")
    with client(database_path, {}, FakeVmHerdFs()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "box"})
            socket.receive_json()
            assert "result" in socket.receive_json()
            call(socket, "create_vm", {"organization_id": 2, "name": "box"}, id=2)
            socket.receive_json()
            assert "result" in socket.receive_json()


def test_invalid_names_are_invalid_params(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    with client(database_path, {}, FakeVmHerdFs()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            for name in ["", "a/b", ".", "..", "a\0b"]:
                call(socket, "create_vm", {"organization_id": 1, "name": name})
                assert socket.receive_json()["error"]["code"] == -32602, name


def test_existing_directory_blocks_the_name_and_leaves_no_row(database_path: str) -> None:
    add_organization(database_path, *TRUENAS)
    os.makedirs(f"{Path(database_path).parent}/workdir/truenas/suspicious-cartwright")
    with client(database_path, {}, FakeVmHerdFs()) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "create_vm", {"organization_id": 1, "name": "suspicious-cartwright"})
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
    with client(database_path, {}, fs) as test_client:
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
    with client(database_path, {}, fs) as test_client:
        fs.error = VmHerdFsError("foreign mount at /home/themylogin/Dev/truenas")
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
    with client(database_path, {}, fs) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            call(socket, "mount_vm", {"id": 1})
            assert socket.receive_json()["error"]["code"] == -32602
            call(socket, "mount_vm", {"id": 7})
            assert socket.receive_json()["error"]["code"] == -32602

    assert fs.calls == []
