import json

import httpx2
import pytest

from vm_herd.jsonrpc import JsonRpcError
from vm_herd.vm_herd_fs import FallbackJson, OverlayJson, VmHerdFs


def daemon(requests: list[httpx2.Request], body: object) -> httpx2.MockTransport:
    def handle(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json=body)

    return httpx2.MockTransport(handle)


@pytest.mark.anyio
async def test_mount_posts_a_jsonrpc_request_to_api() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": None})) as http:
        await VmHerdFs("http://192.168.0.10:8742", http, 1000, 1000).mount(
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
            "squash": {"uid": 1000, "gid": 1000},
        },
    }


@pytest.mark.anyio
async def test_mount_with_overlay_sends_it_next_to_squash() -> None:
    overlay: OverlayJson = {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]}
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": None})) as http:
        await VmHerdFs("http://192.168.0.10:8742", http, 1000, 1000).mount(
            "cattle", "/srv/vm-herd/workdir/truenas/box", "/home/themylogin/Dev/truenas", overlay
        )

    assert json.loads(requests[0].content)["params"] == {
        "type": "cattle",
        "src": "/srv/vm-herd/workdir/truenas/box",
        "dst": "/home/themylogin/Dev/truenas",
        "squash": {"uid": 1000, "gid": 1000},
        "overlay": {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]},
    }


@pytest.mark.anyio
async def test_mount_with_fallback_sends_it_next_to_overlay_and_squash() -> None:
    overlay: OverlayJson = {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]}
    fallback: FallbackJson = {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"}
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": None})) as http:
        await VmHerdFs("http://192.168.0.10:8742", http, 1000, 1000).mount(
            "cattle", "/srv/vm-herd/workdir/truenas/box", "/home/themylogin/Dev/truenas", overlay, fallback
        )

    assert json.loads(requests[0].content)["params"] == {
        "type": "cattle",
        "src": "/srv/vm-herd/workdir/truenas/box",
        "dst": "/home/themylogin/Dev/truenas",
        "squash": {"uid": 1000, "gid": 1000},
        "overlay": {"src": "/home/themylogin/Dev/.vm-herd/truenas/overlay", "directories": [".idea"]},
        "fallback": {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"},
    }


@pytest.mark.anyio
async def test_umount_sends_the_dst() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": None})) as http:
        fs = VmHerdFs("http://192.168.0.10:8742", http, 1000, 1000)
        await fs.umount("/home/themylogin/Dev/truenas")

    assert json.loads(requests[0].content) == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "umount",
        "params": {"dst": "/home/themylogin/Dev/truenas"},
    }


@pytest.mark.anyio
async def test_jsonrpc_error_raises_with_the_daemon_message() -> None:
    body = {"jsonrpc": "2.0", "id": 1, "error": {"code": -32602, "message": "dst: not a directory"}}
    async with httpx2.AsyncClient(transport=daemon([], body)) as http:
        with pytest.raises(JsonRpcError, match="^dst: not a directory$") as raised:
            await VmHerdFs("http://192.168.0.10:8742", http, 1000, 1000).mount("cattle", "/a", "/b")

    assert raised.value.code == -32602


@pytest.mark.anyio
async def test_mounts_returns_the_items() -> None:
    items = [
        {
            "type": "cattle",
            "src": None,
            "dst": "/home/themylogin/Dev/truenas",
            "overlay": {"src": "/o", "directories": [".idea"]},
            "fallback": {"src": "/f"},
            "squash": {"uid": 1000, "gid": 1000},
        },
        {
            "type": "pet",
            "src": "/srv/w/personal/x",
            "dst": "/home/themylogin/Dev/x",
            "overlay": None,
            "fallback": None,
            "squash": None,
        },
    ]
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": items})) as http:
        result = await VmHerdFs("http://192.168.0.10:8742", http, 1000, 1000).mounts()

    assert result == items
    assert json.loads(requests[0].content) == {"jsonrpc": "2.0", "id": 1, "method": "mounts", "params": {}}


@pytest.mark.anyio
async def test_bind_sends_the_store_and_the_host_directory() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": None})) as http:
        await VmHerdFs("http://192.168.0.10:8742", http, 1000, 1000).bind(
            "/home/themylogin/Dev/truenas-skills", "/srv/vm-herd/workdir/truenas/box"
        )

    assert json.loads(requests[0].content) == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "bind",
        "params": {"src": "/home/themylogin/Dev/truenas-skills", "dst": "/srv/vm-herd/workdir/truenas/box"},
    }


@pytest.mark.anyio
async def test_unbind_sends_the_host_directory() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": None})) as http:
        await VmHerdFs("http://192.168.0.10:8742", http, 1000, 1000).unbind("/srv/vm-herd/workdir/truenas/box")

    assert json.loads(requests[0].content) == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "unbind",
        "params": {"dst": "/srv/vm-herd/workdir/truenas/box"},
    }


@pytest.mark.anyio
async def test_binds_returns_the_items() -> None:
    items = [{"src": "/home/themylogin/Dev/truenas-skills", "dst": "/srv/vm-herd/workdir/truenas/box"}]
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": items})) as http:
        result = await VmHerdFs("http://192.168.0.10:8742", http, 1000, 1000).binds()

    assert result == items
    assert json.loads(requests[0].content) == {"jsonrpc": "2.0", "id": 1, "method": "binds", "params": {}}


@pytest.mark.anyio
async def test_refused_connection_raises() -> None:
    async with httpx2.AsyncClient() as http:
        with pytest.raises(httpx2.ConnectError):
            await VmHerdFs("http://127.0.0.1:1", http, 1000, 1000).mounts()
