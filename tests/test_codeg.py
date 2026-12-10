import json
from pathlib import Path

import httpx2
import pytest

from vm_herd.codeg import Codeg, SessionSnapshot, TabActivity, TabSaveRefused, TurnAt

RECORDED = Path(__file__).parent / "codeg_0_42_0"


def recorded_codeg(requests: list[httpx2.Request]) -> httpx2.MockTransport:
    def handle(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        method = request.url.path.removeprefix("/api/")
        return httpx2.Response(200, content=(RECORDED / f"{method}.json").read_bytes())

    return httpx2.MockTransport(handle)


@pytest.mark.anyio
async def test_open_tab_activity_joins_open_tabs_with_conversations_and_snapshots() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        activity = await Codeg("192.168.0.254", "secret", http).open_tab_activity()

    assert activity == [TabActivity("pending_review", 0), TabActivity("in_progress", 0)]
    assert [str(request.url) for request in requests] == [
        "http://192.168.0.254:3080/api/list_opened_tabs",
        "http://192.168.0.254:3080/api/list_all_conversations",
        "http://192.168.0.254:3080/api/acp_get_session_snapshot_by_conversation",
        "http://192.168.0.254:3080/api/acp_get_session_snapshot_by_conversation",
    ]
    assert json.loads(requests[1].content) == {"includeChildren": True}


@pytest.mark.anyio
async def test_open_tab_activity_counts_running_background_tasks() -> None:
    conversation_ids: list[int] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        method = request.url.path.removeprefix("/api/")
        if method != "acp_get_session_snapshot_by_conversation":
            return httpx2.Response(200, content=(RECORDED / f"{method}.json").read_bytes())
        conversation_id = json.loads(request.content)["conversationId"]
        conversation_ids.append(conversation_id)
        if conversation_id != 9:
            return httpx2.Response(200, content=b"null")
        snapshot = json.loads((RECORDED / "acp_get_session_snapshot_by_conversation.json").read_bytes())
        snapshot["async_tasks"] = [{"task_id": "bnggttsh6", "task_type": "shell", "state": "running"}]
        return httpx2.Response(200, json=snapshot)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as http:
        activity = await Codeg("192.168.0.254", "secret", http).open_tab_activity()

    assert activity == [TabActivity("pending_review", 1), TabActivity("in_progress", 0)]
    assert conversation_ids == [9, 10]


@pytest.mark.anyio
async def test_open_tab_conversations_lists_conversations_in_tab_order() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        conversations = await Codeg("192.168.0.254", "secret", http).open_tab_conversations()

    assert [(conversation["id"], conversation["title"]) for conversation in conversations] == [
        (9, "FUSE filesystem instead of bindfs"),
        (10, "Tab interface HTML proof of concept"),
    ]


@pytest.mark.anyio
async def test_open_tab_appends_an_inactive_tab_and_retries_a_refused_save() -> None:
    saves: list[dict[str, object]] = []
    versions = iter([88, 89])

    def handle(request: httpx2.Request) -> httpx2.Response:
        if request.url.path == "/api/list_opened_tabs":
            tab = {
                "id": 486,
                "folder_id": 1,
                "conversation_id": 8,
                "agent_type": "claude_code",
                "position": 0,
                "is_active": True,
                "is_pinned": True,
            }
            return httpx2.Response(200, json={"items": [tab], "version": next(versions)})
        saves.append(json.loads(request.content))
        return httpx2.Response(200, json={"accepted": len(saves) == 2, "version": 90, "tabs": []})

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as http:
        await Codeg("192.168.0.254", "secret", http).open_tab(1, 10)

    assert [save["expectedVersion"] for save in saves] == [88, 89]
    assert saves[1] == {
        "expectedVersion": 89,
        "origin": "vm-herd",
        "items": [
            {
                "id": 486,
                "folder_id": 1,
                "conversation_id": 8,
                "agent_type": "claude_code",
                "position": 0,
                "is_active": True,
                "is_pinned": True,
            },
            {
                "id": 0,
                "folder_id": 1,
                "conversation_id": 10,
                "agent_type": "claude_code",
                "position": 1,
                "is_active": False,
                "is_pinned": False,
            },
        ],
    }


@pytest.mark.anyio
async def test_every_request_carries_the_bearer_token() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        await Codeg("192.168.0.254", "secret", http).open_tab_activity()

    assert [request.headers["Authorization"] for request in requests] == ["Bearer secret"] * 4


@pytest.mark.anyio
async def test_wrong_secret_raises() -> None:
    transport = httpx2.MockTransport(lambda request: httpx2.Response(401))
    async with httpx2.AsyncClient(transport=transport) as http:
        with pytest.raises(httpx2.HTTPStatusError):
            await Codeg("192.168.0.254", "wrong", http).open_tab_activity()


@pytest.mark.anyio
async def test_refused_connection_raises() -> None:
    async with httpx2.AsyncClient() as http:
        with pytest.raises(httpx2.ConnectError):
            await Codeg("127.0.0.1", "secret", http).open_tab_activity()


@pytest.mark.anyio
async def test_list_conversations_returns_top_level_conversations() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        conversations = await Codeg("192.168.0.254", "secret", http).list_conversations()

    assert [conversation["id"] for conversation in conversations] == [9, 10, 11]
    assert conversations[0]["external_id"] == "64a20093-b088-4925-b6f4-38ab665e2330"
    assert conversations[0]["folder_id"] == 2
    assert json.loads(requests[0].content) == {}


@pytest.mark.anyio
async def test_folder_finds_the_open_folder_of_a_path() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        codeg = Codeg("192.168.0.254", "secret", http)
        assert await codeg.folder("/root/work") == 1
        assert await codeg.folder("/srv/work") is None

    assert str(requests[0].url) == "http://192.168.0.254:3080/api/list_open_folder_details"


@pytest.mark.anyio
async def test_connect_sends_agent_directory_mode_and_config_values() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        connection_id = await Codeg("192.168.0.254", "secret", http).connect(
            "claude_code", "/root/work", "bypassPermissions", {"model": "sonnet", "effort": "high"}
        )

    assert connection_id == "3e49debf-d309-4d67-b80e-24e92e1a8a36"
    assert json.loads(requests[0].content) == {
        "agentType": "claude_code",
        "workingDir": "/root/work",
        "sessionId": None,
        "preferredModeId": "bypassPermissions",
        "preferredConfigValues": {"model": "sonnet", "effort": "high"},
    }


@pytest.mark.anyio
async def test_connect_resumes_a_session() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        await Codeg("192.168.0.254", "secret", http).connect(
            "claude_code", "/root/work", "bypassPermissions", {}, "64a20093-b088-4925-b6f4-38ab665e2330"
        )

    assert json.loads(requests[0].content)["sessionId"] == "64a20093-b088-4925-b6f4-38ab665e2330"
    assert json.loads(requests[0].content)["preferredConfigValues"] == {}


@pytest.mark.anyio
async def test_prompt_sends_one_text_block_with_the_folder() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        codeg = Codeg("192.168.0.254", "secret", http)
        await codeg.prompt("ec456e7f", "Run the tests", 1)
        await codeg.prompt("ec456e7f", "Continue", 1, 7)

    assert [json.loads(request.content) for request in requests] == [
        {"connectionId": "ec456e7f", "blocks": [{"type": "text", "text": "Run the tests"}], "folderId": 1},
        {
            "connectionId": "ec456e7f",
            "blocks": [{"type": "text", "text": "Continue"}],
            "folderId": 1,
            "conversationId": 7,
        },
    ]


@pytest.mark.anyio
async def test_conversation_of_reads_the_connection_snapshot() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        conversation_id = await Codeg("192.168.0.254", "secret", http).conversation_of("3e49debf")

    assert conversation_id == 7
    assert str(requests[0].url) == "http://192.168.0.254:3080/api/acp_get_session_snapshot"
    assert json.loads(requests[0].content) == {"connectionId": "3e49debf"}


@pytest.mark.anyio
async def test_snapshot_by_conversation_of_a_live_connection() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        snapshot = await Codeg("192.168.0.254", "secret", http).snapshot_by_conversation(7)

    assert snapshot == SessionSnapshot("3e49debf-d309-4d67-b80e-24e92e1a8a36", "connected", 0, False, 0)
    assert json.loads(requests[0].content) == {"conversationId": 7}


@pytest.mark.anyio
async def test_snapshot_counts_open_tool_calls_and_a_pending_permission() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        snapshot = json.loads((RECORDED / "acp_get_session_snapshot_by_conversation.json").read_bytes())
        snapshot["status"] = "prompting"
        snapshot["active_tool_calls"] = [{"status": "completed"}, {"status": "pending"}, {"status": "in_progress"}]
        snapshot["pending_permission"] = {"request_id": "1"}
        return httpx2.Response(200, json=snapshot)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as http:
        snapshot = await Codeg("192.168.0.254", "secret", http).snapshot_by_conversation(7)

    assert snapshot == SessionSnapshot("3e49debf-d309-4d67-b80e-24e92e1a8a36", "prompting", 2, True, 0)


@pytest.mark.anyio
async def test_snapshot_counts_running_background_tasks() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        snapshot = json.loads((RECORDED / "acp_get_session_snapshot_by_conversation.json").read_bytes())
        snapshot["async_tasks"] = [
            {"task_id": "bnggttsh6", "task_type": "shell", "state": "running"},
            {"task_id": "b7x2kq9pa", "task_type": "shell", "state": "running"},
            {"task_id": "a1c4zz0rt", "task_type": "shell", "state": "completed"},
        ]
        return httpx2.Response(200, json=snapshot)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as http:
        snapshot = await Codeg("192.168.0.254", "secret", http).snapshot_by_conversation(7)

    assert snapshot is not None
    assert snapshot.running_background_tasks == 2


@pytest.mark.anyio
async def test_snapshot_without_connection_is_none() -> None:
    transport = httpx2.MockTransport(lambda request: httpx2.Response(200, content=b"null"))
    async with httpx2.AsyncClient(transport=transport) as http:
        assert await Codeg("192.168.0.254", "secret", http).snapshot_by_conversation(1) is None


@pytest.mark.anyio
async def test_set_config_option() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        await Codeg("192.168.0.254", "secret", http).set_config_option("ec456e7f", "model", "opus")

    assert json.loads(requests[0].content) == {"connectionId": "ec456e7f", "configId": "model", "valueId": "opus"}


@pytest.mark.anyio
async def test_turn_returns_the_last_turn_of_the_page_that_ends_at_the_index() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        turn_at = await Codeg("192.168.0.254", "secret", http).turn(7, 1, 1)

    assert turn_at.total == 2
    assert turn_at.turn is not None
    assert turn_at.turn["id"] == "turn-1"
    assert turn_at.turn["blocks"] == [{"type": "text", "text": "OK"}]
    assert json.loads(requests[0].content) == {"conversationId": 7, "folderId": 1, "beforeIndex": 2, "limit": 1}


@pytest.mark.anyio
async def test_turn_past_the_end_is_none() -> None:
    requests: list[httpx2.Request] = []
    async with httpx2.AsyncClient(transport=recorded_codeg(requests)) as http:
        turn_at = await Codeg("192.168.0.254", "secret", http).turn(7, 1, 2)

    assert turn_at == TurnAt(None, 2)
    assert json.loads(requests[0].content)["beforeIndex"] == 3


@pytest.mark.anyio
async def test_turn_count_asks_for_an_empty_page() -> None:
    page = {"turns": [], "turns_offset": 0, "turns_total": 35}
    requests: list[httpx2.Request] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json=page)

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as http:
        assert await Codeg("192.168.0.254", "secret", http).turn_count(9, 2) == 35

    assert json.loads(requests[0].content) == {"conversationId": 9, "folderId": 2, "beforeIndex": 0, "limit": 1}


@pytest.mark.anyio
async def test_open_tab_gives_up_after_five_refused_saves() -> None:
    saves = 0

    def handle(request: httpx2.Request) -> httpx2.Response:
        nonlocal saves
        if request.url.path == "/api/list_opened_tabs":
            return httpx2.Response(200, json={"items": [], "version": 88})
        saves += 1
        return httpx2.Response(200, json={"accepted": False, "version": 88, "tabs": []})

    async with httpx2.AsyncClient(transport=httpx2.MockTransport(handle)) as http:
        with pytest.raises(TabSaveRefused, match="codeg on 192.168.0.254 refused the tab save 5 times"):
            await Codeg("192.168.0.254", "secret", http).open_tab(1, 10)

    assert saves == 5
