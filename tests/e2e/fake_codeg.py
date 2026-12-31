import os
import socket
from typing import Any

from starlette.applications import Starlette
from starlette.middleware import Middleware
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, Response
from starlette.routing import Route
import uvicorn

statuses: list[str] = []
sessions: list[dict[str, Any]] = []
connections: dict[str, int | None] = {}
available = True


def authorized(request: Request) -> bool:
    return request.headers.get("Authorization") == f"Bearer {os.environ['CODEG_BEARER']}"


def conversation(id: int, status: str) -> dict[str, Any]:
    return {
        "id": id,
        "folder_id": 1,
        "title": f"Conversation {id}",
        "status": status,
        "agent_type": "claude_code",
        "external_id": f"session-{id}",
        "created_at": "2026-11-28T14:22:15.775868255Z",
        "updated_at": "2026-11-28T14:22:16.831422127Z",
    }


async def list_opened_tabs(request: Request) -> Response:
    if not authorized(request):
        return Response(status_code=401)
    return JSONResponse({"items": [{"conversation_id": id} for id in range(len(statuses))], "version": 1})


async def save_opened_tabs(request: Request) -> Response:
    if not authorized(request):
        return Response(status_code=401)
    return JSONResponse({"accepted": True, "version": 2, "tabs": []})


async def list_all_conversations(request: Request) -> Response:
    if not authorized(request):
        return Response(status_code=401)
    conversations = [conversation(id, status) for id, status in enumerate(statuses)]
    return JSONResponse(conversations + [session["conversation"] for session in sessions])


async def list_open_folder_details(request: Request) -> Response:
    if not authorized(request):
        return Response(status_code=401)
    return JSONResponse([{"id": 1, "path": "/root/work"}])


async def acp_connect(request: Request) -> Response:
    if not authorized(request):
        return Response(status_code=401)
    params = await request.json()
    connection_id = f"connection-{len(connections)}"
    connections[connection_id] = next(
        (session["conversation"]["id"] for session in sessions if session["external_id"] == params["sessionId"]),
        None,
    )
    return JSONResponse(connection_id)


async def acp_prompt(request: Request) -> Response:
    if not authorized(request):
        return Response(status_code=401)
    params = await request.json()
    text = params["blocks"][0]["text"]
    turn = {"role": "user", "blocks": [{"type": "text", "text": text}], "timestamp": "2026-11-28T14:22:15.815Z"}
    reply = {"role": "assistant", "blocks": [{"type": "text", "text": "OK"}], "timestamp": "2026-11-28T14:22:16.810Z"}
    if connections[params["connectionId"]] is None:
        # Far above the ids that set_statuses gives, so the busy tests never see a session.
        id = 1000 + len(sessions)
        sessions.append(
            {"conversation": conversation(id, "pending_review"), "external_id": f"session-{id}", "turns": []}
        )
        connections[params["connectionId"]] = id
    session = next(
        session for session in sessions if session["conversation"]["id"] == connections[params["connectionId"]]
    )
    session["turns"] += [turn, reply]
    return JSONResponse(None)


def snapshot(connection_id: str) -> dict[str, Any]:
    return {
        "connection_id": connection_id,
        "conversation_id": connections[connection_id],
        "folder_id": 1,
        "status": "connected",
        "pending_permission": None,
        "active_tool_calls": [],
    }


async def acp_get_session_snapshot(request: Request) -> Response:
    if not authorized(request):
        return Response(status_code=401)
    return JSONResponse(snapshot((await request.json())["connectionId"]))


async def acp_get_session_snapshot_by_conversation(request: Request) -> Response:
    if not authorized(request):
        return Response(status_code=401)
    id = (await request.json())["conversationId"]
    return JSONResponse(next((snapshot(key) for key, value in connections.items() if value == id), None))


async def acp_set_config_option(request: Request) -> Response:
    if not authorized(request):
        return Response(status_code=401)
    return JSONResponse(None)


async def get_folder_conversation_turns(request: Request) -> Response:
    if not authorized(request):
        return Response(status_code=401)
    params = await request.json()
    session = next(session for session in sessions if session["conversation"]["id"] == params["conversationId"])
    end = min(params["beforeIndex"], len(session["turns"]))
    start = max(0, end - params["limit"])
    turns = [turn | {"id": f"turn-{index}"} for index, turn in enumerate(session["turns"])][start:end]
    return JSONResponse({"turns": turns, "turns_offset": start, "turns_total": len(session["turns"])})


async def set_statuses(request: Request) -> Response:
    statuses[:] = await request.json()
    return Response()


async def set_available(request: Request) -> Response:
    global available
    available = (await request.json())["available"]
    return Response()


async def unavailable_api(request: Request, call_next: RequestResponseEndpoint) -> Response:
    if not available and request.url.path.startswith("/api/"):
        return Response(status_code=503)
    return await call_next(request)


async def workspace(request: Request) -> Response:
    return HTMLResponse(f"<h1>codeg workspace {request.url.hostname}</h1><input id='scratch'>")


app = Starlette(
    routes=[
        Route("/api/list_opened_tabs", list_opened_tabs, methods=["POST"]),
        Route("/api/save_opened_tabs", save_opened_tabs, methods=["POST"]),
        Route("/api/list_all_conversations", list_all_conversations, methods=["POST"]),
        Route("/api/list_open_folder_details", list_open_folder_details, methods=["POST"]),
        Route("/api/acp_connect", acp_connect, methods=["POST"]),
        Route("/api/acp_prompt", acp_prompt, methods=["POST"]),
        Route("/api/acp_get_session_snapshot", acp_get_session_snapshot, methods=["POST"]),
        Route(
            "/api/acp_get_session_snapshot_by_conversation", acp_get_session_snapshot_by_conversation, methods=["POST"]
        ),
        Route("/api/acp_set_config_option", acp_set_config_option, methods=["POST"]),
        Route("/api/get_folder_conversation_turns", get_folder_conversation_turns, methods=["POST"]),
        Route("/control/statuses", set_statuses, methods=["POST"]),
        Route("/control/available", set_available, methods=["POST"]),
        Route("/workspace", workspace),
    ],
    middleware=[Middleware(BaseHTTPMiddleware, dispatch=unavailable_api)],
)

uvicorn.Server(uvicorn.Config(app)).run(sockets=[socket.create_server(("0.0.0.0", port)) for port in (3080, 3081)])
