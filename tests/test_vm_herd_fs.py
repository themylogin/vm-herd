import json

import httpx2
import pytest

from vm_herd.jsonrpc import JsonRpcError
from vm_herd.vm_herd_fs import VmHerdFs


def daemon(requests: list[httpx2.Request], body: object) -> httpx2.MockTransport:
    def handle(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json=body)

    return httpx2.MockTransport(handle)


@pytest.mark.anyio
async def test_mount_posts_a_jsonrpc_request_to_api() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": None})) as http:
        await VmHerdFs("http://192.168.0.10:8742", http).mount(
            "pet", "/srv/vm-herd/workdir/personal/workstation", "/home/themylogin/Dev/workstation"
        )

    assert [str(request.url) for request in requests] == ["http://192.168.0.10:8742/api"]
    assert json.loads(requests[0].content) == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "mount",
        "params": {
            "type": "pet",
            "src": "/srv/vm-herd/workdir/personal/workstation",
            "dst": "/home/themylogin/Dev/workstation",
        },
    }


@pytest.mark.anyio
async def test_jsonrpc_error_raises_with_the_daemon_message() -> None:
    body = {"jsonrpc": "2.0", "id": 1, "error": {"code": -32602, "message": "dst: not a directory"}}
    async with httpx2.AsyncClient(transport=daemon([], body)) as http:
        with pytest.raises(JsonRpcError, match="^dst: not a directory$"):
            await VmHerdFs("http://192.168.0.10:8742", http).mount("cattle", "/a", "/b")


@pytest.mark.anyio
async def test_mounts_returns_the_items() -> None:
    items = [
        {"type": "cattle", "src": None, "dst": "/home/themylogin/Dev/truenas", "overlay": None, "squash": None},
        {"type": "pet", "src": "/srv/w/personal/x", "dst": "/home/themylogin/Dev/x", "overlay": None, "squash": None},
    ]
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": items})) as http:
        result = await VmHerdFs("http://192.168.0.10:8742", http).mounts()

    assert result == items
    assert json.loads(requests[0].content) == {"jsonrpc": "2.0", "id": 1, "method": "mounts", "params": {}}


@pytest.mark.anyio
async def test_refused_connection_raises() -> None:
    async with httpx2.AsyncClient() as http:
        with pytest.raises(httpx2.ConnectError):
            await VmHerdFs("http://127.0.0.1:1", http).mounts()
