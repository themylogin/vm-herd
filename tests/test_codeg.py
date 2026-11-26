import json
from pathlib import Path

import httpx2
import pytest

from vm_herd.codeg import Codeg

RECORDED = Path(__file__).parent / "codeg_0_42_0"


def recorded_codeg(requests: list[httpx2.Request]) -> httpx2.MockTransport:
    def handle(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        method = request.url.path.removeprefix("/api/")
        return httpx2.Response(200, content=(RECORDED / f"{method}.json").read_bytes())

    return httpx2.MockTransport(handle)


@pytest.mark.anyio
async def test_open_tab_statuses_joins_open_tabs_with_conversations() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        statuses = await Codeg("192.168.0.254", "secret", http).open_tab_statuses()

    assert statuses == ["pending_review", "in_progress"]
    assert [str(request.url) for request in requests] == [
        "http://192.168.0.254:3080/api/list_opened_tabs",
        "http://192.168.0.254:3080/api/list_all_conversations",
    ]
    assert json.loads(requests[1].content) == {"includeChildren": True}


@pytest.mark.anyio
async def test_every_request_carries_the_bearer_token() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        await Codeg("192.168.0.254", "secret", http).open_tab_statuses()

    assert [request.headers["Authorization"] for request in requests] == ["Bearer secret", "Bearer secret"]


@pytest.mark.anyio
async def test_wrong_secret_raises() -> None:
    transport = httpx2.MockTransport(lambda request: httpx2.Response(401))
    async with httpx2.AsyncClient(transport=transport) as http:
        with pytest.raises(httpx2.HTTPStatusError):
            await Codeg("192.168.0.254", "wrong", http).open_tab_statuses()


@pytest.mark.anyio
async def test_refused_connection_raises() -> None:
    async with httpx2.AsyncClient() as http:
        with pytest.raises(httpx2.ConnectError):
            await Codeg("127.0.0.1", "secret", http).open_tab_statuses()
