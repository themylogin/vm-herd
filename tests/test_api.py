from starlette.testclient import TestClient

from tests.conftest import add_organization, add_vms
from vm_herd.app import create_app
from vm_herd.codeg import ConversationStatus


def client(database_path: str, statuses: dict[str, list[ConversationStatus]]) -> TestClient:
    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        return statuses.get(ip, [])

    return TestClient(create_app(database_path, fetch_statuses))


def test_list_vms_returns_rows_in_id_order_with_busy_state(database_path: str) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0)
    add_organization(database_path, "personal", "Personal", 1)
    add_vms(database_path, 1, "192.168.0.254")
    add_vms(database_path, 2, "192.168.0.198")
    with client(database_path, {"192.168.0.254": ["in_progress"]}) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.receive_json()
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 1})
            assert socket.receive_json() == {
                "jsonrpc": "2.0",
                "result": [
                    {"id": 1, "organization_id": 1, "ip": "192.168.0.254", "title": "192.168.0.254", "busy": True},
                    {"id": 2, "organization_id": 2, "ip": "192.168.0.198", "title": "192.168.0.198", "busy": False},
                ],
                "id": 1,
            }


def test_rename_stores_title_and_notifies_every_client(database_path: str) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0)
    add_vms(database_path, 1, "192.168.0.254")
    with client(database_path, {}) as test_client:
        with test_client.websocket_connect("/rpc") as renamer, test_client.websocket_connect("/rpc") as watcher:
            renamer.send_json(
                {"jsonrpc": "2.0", "method": "rename_vm", "params": {"id": 1, "title": "build box"}, "id": 1}
            )
            notification = {
                "jsonrpc": "2.0",
                "method": "vm_updated",
                "params": {"id": 1, "organization_id": 1, "ip": "192.168.0.254", "title": "build box", "busy": False},
            }
            assert renamer.receive_json() == notification
            assert renamer.receive_json() == {"jsonrpc": "2.0", "result": None, "id": 1}
            assert watcher.receive_json() == notification

    with client(database_path, {}) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "list_vms", "id": 2})
            assert socket.receive_json()["result"][0]["title"] == "build box"


def test_rename_of_unknown_vm_is_invalid_params(database_path: str) -> None:
    with client(database_path, {}) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "rename_vm", "params": {"id": 7, "title": "x"}, "id": 1})
            assert socket.receive_json()["error"]["code"] == -32602


def test_unknown_method(database_path: str) -> None:
    with client(database_path, {}) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "nope", "id": 1})
            assert socket.receive_json()["error"]["code"] == -32601


def test_busy_change_reaches_every_client(database_path: str) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0)
    add_vms(database_path, 1, "192.168.0.254")
    statuses: dict[str, list[ConversationStatus]] = {}
    with client(database_path, statuses) as test_client:
        with test_client.websocket_connect("/rpc") as first, test_client.websocket_connect("/rpc") as second:
            statuses["192.168.0.254"] = ["in_progress"]
            notification = {
                "jsonrpc": "2.0",
                "method": "vm_updated",
                "params": {
                    "id": 1,
                    "organization_id": 1,
                    "ip": "192.168.0.254",
                    "title": "192.168.0.254",
                    "busy": True,
                },
            }
            assert first.receive_json() == notification
            assert second.receive_json() == notification


def test_list_organizations_orders_by_order_then_id(database_path: str) -> None:
    add_organization(database_path, "personal", "Personal", 1)
    add_organization(database_path, "truenas", "TrueNAS", 0)
    with client(database_path, {}) as test_client:
        with test_client.websocket_connect("/rpc") as socket:
            socket.send_json({"jsonrpc": "2.0", "method": "list_organizations", "id": 1})
            assert socket.receive_json()["result"] == [
                {"id": 2, "name": "truenas", "title": "TrueNAS"},
                {"id": 1, "name": "personal", "title": "Personal"},
            ]
