import json

import httpx2
import pytest

from vm_herd.jsonrpc import JsonRpcError
from vm_herd.vm_herd_vm import VmHerdVm


def daemon(requests: list[httpx2.Request], body: object) -> httpx2.MockTransport:
    def handle(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json=body)

    return httpx2.MockTransport(handle)


@pytest.mark.anyio
async def test_create_vm_posts_all_params_to_api_and_returns_the_machine() -> None:
    machine = {"name": "truenas-suspicious-cartwright", "state": "poweroff", "mac": "08:00:27:5e:1a:9f"}
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": machine})) as http:
        result = await VmHerdVm("http://host.docker.internal:8743", http).create_vm(
            "truenas-suspicious-cartwright", "TrueNAS-25.10", "Debian_64", 4, 6144, 6, 16, "enp3s0", True
        )

    assert result == machine
    assert [str(request.url) for request in requests] == ["http://host.docker.internal:8743/api"]
    assert json.loads(requests[0].content) == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "create_vm",
        "params": {
            "name": "truenas-suspicious-cartwright",
            "template": "TrueNAS-25.10",
            "os_type": "Debian_64",
            "cpus": 4,
            "memory": 6144,
            "disks": 6,
            "disk_size": 16,
            "bridge_adapter": "enp3s0",
            "efi": True,
        },
    }


@pytest.mark.anyio
async def test_create_vm_from_iso_posts_a_null_template_and_the_iso() -> None:
    machine = {"name": "template-build-Ubuntu-CLI", "state": "poweroff", "mac": "08:00:27:5e:1a:9f"}
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": machine})) as http:
        result = await VmHerdVm("http://host.docker.internal:8743", http).create_vm_from_iso(
            "template-build-Ubuntu-CLI",
            "Debian_64",
            4,
            6144,
            1,
            100,
            "enp3s0.30",
            False,
            "/home/themylogin/Dev/.vm-herd/vm-herd/cache/ubuntu-26.04.1-live-server-amd64-remaster-v1.iso",
        )

    assert result == machine
    assert json.loads(requests[0].content) == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "create_vm",
        "params": {
            "name": "template-build-Ubuntu-CLI",
            "template": None,
            "os_type": "Debian_64",
            "cpus": 4,
            "memory": 6144,
            "disks": 1,
            "disk_size": 100,
            "bridge_adapter": "enp3s0.30",
            "efi": False,
            "iso": "/home/themylogin/Dev/.vm-herd/vm-herd/cache/ubuntu-26.04.1-live-server-amd64-remaster-v1.iso",
        },
    }


@pytest.mark.anyio
async def test_create_template_posts_the_machine_name_and_the_template() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": None})) as http:
        await VmHerdVm("http://host.docker.internal:8743", http).create_template(
            "template-build-Ubuntu-CLI", "Ubuntu-CLI", {"workdir": "/root/work", "vm": {"cpus": 4}}
        )

    assert json.loads(requests[0].content) == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "create_template",
        "params": {
            "vm": "template-build-Ubuntu-CLI",
            "name": "Ubuntu-CLI",
            "template": {"workdir": "/root/work", "vm": {"cpus": 4}},
        },
    }


@pytest.mark.anyio
async def test_eject_iso_sends_the_machine_name() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": None})) as http:
        await VmHerdVm("http://host.docker.internal:8743", http).eject_iso("template-build-Ubuntu-CLI")

    assert json.loads(requests[0].content) == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "eject_iso",
        "params": {"name": "template-build-Ubuntu-CLI"},
    }


@pytest.mark.anyio
async def test_list_templates_and_list_vms_return_the_items() -> None:
    templates = [{"name": "TrueNAS-25.10", "template": {"vm": {"cpus": 4}}}]
    machines = [{"name": "build", "state": "running", "mac": "08:00:27:a1:b2:c3"}]
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": templates})) as http:
        assert await VmHerdVm("http://host.docker.internal:8743", http).list_templates() == templates
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": machines})) as http:
        assert await VmHerdVm("http://host.docker.internal:8743", http).list_vms() == machines

    assert [json.loads(request.content) for request in requests] == [
        {"jsonrpc": "2.0", "id": 1, "method": "list_templates", "params": {}},
        {"jsonrpc": "2.0", "id": 1, "method": "list_vms", "params": {}},
    ]


@pytest.mark.anyio
async def test_start_and_stop_send_the_machine_name() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": None})) as http:
        await VmHerdVm("http://host.docker.internal:8743", http).start_vm("truenas-box")
        await VmHerdVm("http://host.docker.internal:8743", http).stop_vm("truenas-box")

    assert [json.loads(request.content) for request in requests] == [
        {"jsonrpc": "2.0", "id": 1, "method": "start_vm", "params": {"name": "truenas-box"}},
        {"jsonrpc": "2.0", "id": 1, "method": "stop_vm", "params": {"name": "truenas-box"}},
    ]


@pytest.mark.anyio
async def test_destroy_sends_the_machine_name() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": None})) as http:
        await VmHerdVm("http://host.docker.internal:8743", http).destroy_vm("truenas-box")

    assert [str(request.url) for request in requests] == ["http://host.docker.internal:8743/api"]
    assert json.loads(requests[0].content) == {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "destroy_vm",
        "params": {"name": "truenas-box"},
    }


@pytest.mark.anyio
async def test_vm_ip_sends_the_machine_name_and_returns_the_address_or_none() -> None:
    requests: list[httpx2.Request] = []
    found = {"jsonrpc": "2.0", "id": 1, "result": "192.168.0.42"}
    async with httpx2.AsyncClient(transport=daemon(requests, found)) as http:
        assert await VmHerdVm("http://host.docker.internal:8743", http).vm_ip("truenas-box") == "192.168.0.42"
    async with httpx2.AsyncClient(transport=daemon(requests, {"jsonrpc": "2.0", "id": 1, "result": None})) as http:
        assert await VmHerdVm("http://host.docker.internal:8743", http).vm_ip("truenas-box") is None

    assert [json.loads(request.content) for request in requests] == [
        {"jsonrpc": "2.0", "id": 1, "method": "vm_ip", "params": {"name": "truenas-box"}},
        {"jsonrpc": "2.0", "id": 1, "method": "vm_ip", "params": {"name": "truenas-box"}},
    ]


@pytest.mark.anyio
async def test_jsonrpc_error_raises_with_the_daemon_message() -> None:
    body = {"jsonrpc": "2.0", "id": 1, "error": {"code": -32602, "message": "name: taken"}}
    async with httpx2.AsyncClient(transport=daemon([], body)) as http:
        with pytest.raises(JsonRpcError, match="^name: taken$") as raised:
            await VmHerdVm("http://host.docker.internal:8743", http).start_vm("truenas-box")

    assert raised.value.code == -32602


@pytest.mark.anyio
async def test_refused_connection_raises() -> None:
    async with httpx2.AsyncClient() as http:
        with pytest.raises(httpx2.ConnectError):
            await VmHerdVm("http://127.0.0.1:1", http).list_vms()
