import asyncio
from typing import Any

import httpx2
from mcp import Client
from mcp.client.streamable_http import streamable_http_client


async def session_round_trip() -> list[Any]:
    http = httpx2.AsyncClient(headers={"Authorization": "Bearer e2e-secret"})
    async with Client(streamable_http_client("http://frontend/mcp", http_client=http)) as client:
        created = await client.call_tool("create_session", {"vm_id": 1, "prompt": "Run the tests", "model": "sonnet"})
        assert created.structured_content is not None
        session_id = created.structured_content["id"]
        waited = await client.call_tool("wait_for_session", {"vm_id": 1, "session_id": session_id})
        first = await client.call_tool("read_message", {"vm_id": 1, "session_id": session_id, "index": 0})
    return [waited.structured_content, first.structured_content]


def test_mcp_session_round_trip_through_the_frontend() -> None:
    waited, first = asyncio.run(session_round_trip())

    assert waited["idle"] is True
    assert waited["timed_out"] is False
    assert waited["message_count"] == 2
    assert first == {
        "message": {
            "index": 0,
            "role": "user",
            "blocks": [{"type": "text", "text": "Run the tests"}],
            "timestamp": "2026-11-28T14:22:15.815Z",
        },
        "message_count": 2,
    }


def test_mcp_without_the_token_is_unauthorized() -> None:
    response = httpx2.post("http://frontend/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})

    assert response.status_code == 401
