import asyncio
from copy import deepcopy
from typing import Any

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
import uvicorn

VM = {
    "os_type": "Debian_64",
    "cpus": 4,
    "memory": 6144,
    "disks": 6,
    "disk_size": 16,
    "bridge_adapter": "enp3s0",
    "efi": True,
}
DEFAULTS: dict[str, Any] = {
    "templates": [
        {"name": "Five", "template": {"workdir": "/root/work", "vm": VM}},
        {"name": "Four", "template": {"workdir": "/root/work", "vm": VM}},
        {
            "name": "One-25.04",
            "template": {"workdir": "/root/work", "vm": VM | {"cpus": 2, "memory": 4096, "disks": 2, "disk_size": 8}},
        },
        {"name": "One-25.10", "template": {"workdir": "/root/work", "vm": VM}},
        {"name": "Two", "template": {"workdir": "/root/work", "vm": VM}},
    ],
    "machines": [
        {"name": "one-172.30.0.11", "state": "running", "mac": "08:00:27:00:00:11"},
        {"name": "one-172.30.0.12", "state": "running", "mac": "08:00:27:00:00:12"},
        {"name": "two-172.30.0.13", "state": "running", "mac": "08:00:27:00:00:13"},
    ],
    "errors": {},
    "delays": {},
    "ips": {},
}
state = deepcopy(DEFAULTS)
requests: list[dict[str, Any]] = []


def set_machine_state(name: str, machine_state: str) -> None:
    for machine in state["machines"]:
        if machine["name"] == name:
            machine["state"] = machine_state


async def api(request: Request) -> Response:
    body = await request.json()
    requests.append(body)
    method = body["method"]
    params = body.get("params", {})
    await asyncio.sleep(state["delays"].get(method, 0))
    message = state["errors"].get(method)
    if message is not None:
        return JSONResponse({"jsonrpc": "2.0", "id": body["id"], "error": {"code": -32000, "message": message}})
    result: Any = None
    if method == "list_templates":
        result = state["templates"]
    if method == "list_vms":
        result = state["machines"]
    if method == "create_vm":
        result = {"name": params["name"], "state": "poweroff", "mac": "08:00:27:00:00:99"}
        state["machines"].append(result)
    if method == "start_vm":
        set_machine_state(params["name"], "running")
    if method == "stop_vm":
        set_machine_state(params["name"], "poweroff")
    if method == "destroy_vm":
        if not any(machine["name"] == params["name"] for machine in state["machines"]):
            error = {"code": -32602, "message": f"No VM named {params['name']!r}"}
            return JSONResponse({"jsonrpc": "2.0", "id": body["id"], "error": error})
        state["machines"] = [machine for machine in state["machines"] if machine["name"] != params["name"]]
    if method == "vm_ip":
        result = state["ips"].get(params["name"])
    return JSONResponse({"jsonrpc": "2.0", "id": body["id"], "result": result})


async def set_state(request: Request) -> Response:
    state.clear()
    state.update(deepcopy(DEFAULTS) | await request.json())
    requests.clear()
    return Response()


async def get_requests(request: Request) -> Response:
    return JSONResponse(requests)


app = Starlette(
    routes=[
        Route("/api", api, methods=["POST"]),
        Route("/control/state", set_state, methods=["POST"]),
        Route("/control/requests", get_requests),
    ]
)

uvicorn.run(app, host="0.0.0.0", port=8743)
