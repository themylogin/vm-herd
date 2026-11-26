import os

from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import Route
import uvicorn

statuses: list[str] = []


def authorized(request: Request) -> bool:
    return request.headers.get("Authorization") == f"Bearer {os.environ['CODEG_BEARER']}"


async def list_opened_tabs(request: Request) -> Response:
    if not authorized(request):
        return Response(status_code=401)
    return JSONResponse({"items": [{"conversation_id": id} for id in range(len(statuses))], "version": 1})


async def list_all_conversations(request: Request) -> Response:
    if not authorized(request):
        return Response(status_code=401)
    return JSONResponse([{"id": id, "status": status} for id, status in enumerate(statuses)])


async def set_statuses(request: Request) -> Response:
    statuses[:] = await request.json()
    return Response()


async def workspace(request: Request) -> Response:
    return HTMLResponse(f"<h1>codeg workspace {request.url.hostname}</h1><input id='scratch'>")


app = Starlette(
    routes=[
        Route("/api/list_opened_tabs", list_opened_tabs, methods=["POST"]),
        Route("/api/list_all_conversations", list_all_conversations, methods=["POST"]),
        Route("/control/statuses", set_statuses, methods=["POST"]),
        Route("/workspace", workspace),
    ]
)

uvicorn.run(app, host="0.0.0.0", port=3080)
