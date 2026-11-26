from typing import Any

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route
import uvicorn

mounts: list[dict[str, Any]] = []
binds: list[dict[str, Any]] = []
mount_error: str | None = None
requests: list[dict[str, Any]] = []


async def api(request: Request) -> Response:
    body = await request.json()
    requests.append(body)
    if body["method"] == "mounts":
        return JSONResponse({"jsonrpc": "2.0", "id": body["id"], "result": mounts})
    if body["method"] == "binds":
        return JSONResponse({"jsonrpc": "2.0", "id": body["id"], "result": binds})
    if body["method"] == "bind":
        binds[:] = [item for item in binds if item["dst"] != body["params"]["dst"]] + [body["params"]]
        return JSONResponse({"jsonrpc": "2.0", "id": body["id"], "result": None})
    if body["method"] == "unbind":
        binds[:] = [item for item in binds if item["dst"] != body["params"]["dst"]]
        return JSONResponse({"jsonrpc": "2.0", "id": body["id"], "result": None})
    if mount_error is not None:
        error = {"code": -32000, "message": mount_error}
        return JSONResponse({"jsonrpc": "2.0", "id": body["id"], "error": error})
    return JSONResponse({"jsonrpc": "2.0", "id": body["id"], "result": None})


async def set_state(request: Request) -> Response:
    global mount_error
    state = await request.json()
    mounts[:] = state["mounts"]
    binds.clear()
    mount_error = state["mount_error"]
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

uvicorn.run(app, host="0.0.0.0", port=8742)
