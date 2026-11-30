import json
from pathlib import Path
import time
from typing import Any, cast

import httpx2
from mcp import Client
import pytest
from sqlalchemy import create_engine, update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session
from starlette.testclient import TestClient
from starlette.websockets import WebSocket

from tests.conftest import ANSIBLE, FakeVmHerdFs, FakeVmHerdVm, add_organization, add_vms
from vm_herd.app import create_app
from vm_herd.codeg import Codeg, Conversation, ConversationStatus, SessionSnapshot, Turn, TurnAt
from vm_herd.context import Context
from vm_herd.mcp import create_mcp
from vm_herd.models import Vm
from vm_herd.organizations import AllowedCommands


class FakeCodeg(Codeg):
    def __init__(self) -> None:
        self.conversations: list[Conversation] = [
            {
                "id": 9,
                "folder_id": 1,
                "title": "FUSE filesystem instead of bindfs",
                "status": "pending_review",
                "agent_type": "claude_code",
                "external_id": "64a20093-b088-4925-b6f4-38ab665e2330",
                "created_at": "2026-11-25T20:52:35.309613655Z",
                "updated_at": "2026-11-25T23:34:06.590282515Z",
            },
            {
                "id": 11,
                "folder_id": 1,
                "title": "Run the tests",
                "status": "in_progress",
                "agent_type": "claude_code",
                "external_id": "9850232d-0a46-466d-96f9-e8b9ff875e6f",
                "created_at": "2026-11-28T13:40:00.000000000Z",
                "updated_at": "2026-11-28T13:48:10.589121644Z",
            },
        ]
        self.snapshots: dict[int, SessionSnapshot] = {11: SessionSnapshot("ec456e7f", "prompting", 2, False)}
        self.turns: list[Turn] = [
            {"id": "turn-0", "role": "user", "blocks": [{"type": "text", "text": "Fix the mount"}], "timestamp": "t0"},
            {"id": "turn-1", "role": "assistant", "blocks": [{"type": "text", "text": "Done"}], "timestamp": "t1"},
        ]
        self.timeline: list[tuple[ConversationStatus, SessionSnapshot | None]] = []
        self.reads = 0
        self.connect_error: Exception | None = None
        self.calls: list[tuple[str, Any]] = []

    async def open_tab_conversations(self) -> list[Conversation]:
        return [self.conversations[1]]

    async def open_tab(self, folder_id: int, conversation_id: int) -> None:
        self.calls.append(("open_tab", (folder_id, conversation_id)))

    async def list_conversations(self) -> list[Conversation]:
        if self.timeline:
            status, snapshot = self.timeline[min(self.reads, len(self.timeline) - 1)]
            self.reads += 1
            self.conversations[1]["status"] = status
            self.snapshots = {}
            if snapshot is not None:
                self.snapshots[11] = snapshot
        return self.conversations

    async def folder(self, path: str) -> int | None:
        if path == "/root/work":
            return 1
        return None

    async def connect(
        self, agent_type: str, working_dir: str, mode: str, config_values: dict[str, str], session_id: str | None = None
    ) -> str:
        self.calls.append(("connect", (agent_type, working_dir, mode, config_values, session_id)))
        if self.connect_error is not None:
            raise self.connect_error
        return "3e49debf"

    async def prompt(self, connection_id: str, text: str, folder_id: int, conversation_id: int | None = None) -> None:
        self.calls.append(("prompt", (connection_id, text, folder_id, conversation_id)))

    async def conversation_of(self, connection_id: str) -> int | None:
        return 12

    async def snapshot_by_conversation(self, conversation_id: int) -> SessionSnapshot | None:
        return self.snapshots.get(conversation_id)

    async def set_config_option(self, connection_id: str, config_id: str, value_id: str) -> None:
        self.calls.append(("set_config_option", (connection_id, config_id, value_id)))

    async def turn(self, conversation_id: int, folder_id: int, index: int) -> TurnAt:
        if index < len(self.turns):
            return TurnAt(self.turns[index], len(self.turns))
        return TurnAt(None, len(self.turns))

    async def turn_count(self, conversation_id: int, folder_id: int) -> int:
        return len(self.turns)


class RecordingSocket:
    def __init__(self) -> None:
        self.messages: list[Any] = []

    async def send_text(self, text: str) -> None:
        self.messages.append(json.loads(text))


@pytest.fixture
def context(database_path: str, tmp_path: Path) -> Context:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_organization(database_path, "personal", "Personal", 1, "pet", "Ubuntu-CLI", "/home/themylogin/Dev/%s")
    add_vms(database_path, 1, "192.168.0.254")
    add_vms(database_path, 2, "192.168.0.198")
    sessionmaker = async_sessionmaker(
        create_async_engine(f"sqlite+aiosqlite:///{database_path}"), expire_on_commit=False
    )
    context = Context(
        sessionmaker,
        "/srv/vm-herd",
        f"{tmp_path}/workdir",
        FakeVmHerdFs(),
        FakeVmHerdVm(),
        ANSIBLE,
        "http://192.168.0.3:3082",
        AllowedCommands(f"{tmp_path}/config.yaml"),
    )
    context.running = {1: True}
    return context


@pytest.mark.anyio
async def test_tool_list(context: Context) -> None:
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        tools = await client.list_tools()

    assert [tool.name for tool in tools.tools] == [
        "list_organizations",
        "list_templates",
        "list_vms",
        "create_vm",
        "list_sessions",
        "create_session",
        "get_session_status",
        "wait_for_session",
        "read_message",
        "send_message",
        "set_session_options",
        "run_command",
    ]


@pytest.mark.anyio
async def test_list_organizations(context: Context) -> None:
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        result = await client.call_tool("list_organizations")

    assert result.structured_content == {
        "organizations": [
            {"id": 1, "name": "truenas", "title": "TrueNAS", "type": "cattle", "template": "TrueNAS-*"},
            {"id": 2, "name": "personal", "title": "Personal", "type": "pet", "template": "Ubuntu-CLI"},
        ]
    }


@pytest.mark.anyio
async def test_list_templates(context: Context) -> None:
    vm = {"os_type": "Debian_64", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16, "bridge_adapter": "enp3s0"}
    cast(FakeVmHerdVm, context.vm).templates = [
        {"name": "TrueNAS-25.10", "template": {"workdir": "/root/work", "vm": vm | {"efi": True}}},
        {"name": "Ubuntu-CLI", "template": {"workdir": "/root/work", "vm": vm | {"efi": True}}},
    ]
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        result = await client.call_tool("list_templates", {"organization_id": 1})
        unknown = await client.call_tool("list_templates", {"organization_id": 99})

    assert result.structured_content == {
        "templates": [{"name": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}]
    }
    assert unknown.is_error
    assert "No organization with id 99" in unknown.content[0].text  # type: ignore[union-attr]


@pytest.mark.anyio
async def test_list_vms(context: Context) -> None:
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        one = await client.call_tool("list_vms", {"organization_id": 1})
        every = await client.call_tool("list_vms")

    assert one.structured_content == {
        "vms": [
            {
                "id": 1,
                "organization_id": 1,
                "name": "192.168.0.254",
                "title": "192.168.0.254",
                "ip": "192.168.0.254",
                "running": True,
                "busy": False,
                "provision": None,
            }
        ]
    }
    assert every.structured_content is not None
    assert [vm["id"] for vm in every.structured_content["vms"]] == [1, 2]


@pytest.mark.anyio
async def test_create_vm_notifies_the_pages(context: Context) -> None:
    vm = {"os_type": "Debian_64", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16, "bridge_adapter": "enp3s0"}
    cast(FakeVmHerdVm, context.vm).templates = [
        {"name": "TrueNAS-25.10", "template": {"workdir": "/root/work", "vm": vm | {"efi": True}}}
    ]
    socket = RecordingSocket()
    context.sockets.add(cast(WebSocket, socket))
    params = {"organization_id": 1, "template": "TrueNAS-25.10", "cpus": 4, "memory": 6144, "disks": 6, "disk_size": 16}
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        result = await client.call_tool("create_vm", params | {"name": "suspicious-cartwright"})
        duplicate = await client.call_tool("create_vm", params | {"name": "suspicious-cartwright"})

    assert result.structured_content == {
        "id": 3,
        "organization_id": 1,
        "name": "suspicious-cartwright",
        "title": "suspicious-cartwright",
        "ip": None,
        "running": True,
        "busy": False,
        "provision": None,
    }
    assert [(message["method"], message["params"]["id"]) for message in socket.messages] == [
        ("vm_created", 3),
        ("vm_updated", 3),
    ]
    assert duplicate.is_error
    assert "suspicious-cartwright" in duplicate.content[0].text  # type: ignore[union-attr]


@pytest.mark.anyio
async def test_list_sessions(context: Context) -> None:
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        result = await client.call_tool("list_sessions", {"vm_id": 1})

    assert result.structured_content == {
        "sessions": [
            {
                "id": 11,
                "title": "Run the tests",
                "status": "in_progress",
                "agent_type": "claude_code",
                "created_at": "2026-11-28T13:40:00.000000000Z",
                "updated_at": "2026-11-28T13:48:10.589121644Z",
            }
        ]
    }


@pytest.mark.anyio
async def test_session_tools_name_unknown_vm_and_missing_ip(context: Context, database_path: str) -> None:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.execute(update(Vm).where(Vm.id == 2).values(ip=None))
        session.commit()
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        unknown = await client.call_tool("list_sessions", {"vm_id": 99})
        no_ip = await client.call_tool("list_sessions", {"vm_id": 2})

    assert unknown.is_error
    assert "No VM with id 99" in unknown.content[0].text  # type: ignore[union-attr]
    assert no_ip.is_error
    assert "no IP" in no_ip.content[0].text  # type: ignore[union-attr]


@pytest.mark.anyio
async def test_unreachable_codeg_is_a_tool_error(context: Context) -> None:
    http = httpx2.AsyncClient()
    async with Client(create_mcp(context, lambda ip: Codeg("127.0.0.1", "secret", http)), raise_exceptions=True) as c:
        result = await c.call_tool("list_sessions", {"vm_id": 1})

    assert result.is_error
    assert "ConnectError" in result.content[0].text  # type: ignore[union-attr]


@pytest.mark.anyio
async def test_create_session(context: Context) -> None:
    codeg = FakeCodeg()
    async with Client(create_mcp(context, lambda ip: codeg), raise_exceptions=True) as client:
        result = await client.call_tool("create_session", {"vm_id": 1, "prompt": "Run the tests"})
        tuned = await client.call_tool(
            "create_session", {"vm_id": 1, "prompt": "Run the tests", "model": "sonnet", "effort": "high"}
        )

    assert result.structured_content == {"id": 12}
    assert tuned.structured_content == {"id": 12}
    assert codeg.calls == [
        ("connect", ("claude_code", "/root/work", "bypassPermissions", {}, None)),
        ("prompt", ("3e49debf", "Run the tests", 1, None)),
        ("open_tab", (1, 12)),
        ("connect", ("claude_code", "/root/work", "bypassPermissions", {"model": "sonnet", "effort": "high"}, None)),
        ("prompt", ("3e49debf", "Run the tests", 1, None)),
        ("open_tab", (1, 12)),
    ]


@pytest.mark.anyio
async def test_create_session_rejects_an_unknown_model(context: Context) -> None:
    codeg = FakeCodeg()
    async with Client(create_mcp(context, lambda ip: codeg), raise_exceptions=True) as client:
        result = await client.call_tool("create_session", {"vm_id": 1, "prompt": "Run the tests", "model": "gpt"})

    assert result.is_error
    text = result.content[0].text  # type: ignore[union-attr]
    assert "gpt" in text
    assert all(model in text for model in ("opus", "fable", "sonnet", "haiku"))
    assert codeg.calls == []


@pytest.mark.anyio
async def test_create_session_needs_the_work_directory_open_in_codeg(context: Context, database_path: str) -> None:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.execute(update(Vm).where(Vm.id == 1).values(workdir="/srv/work"))
        session.commit()
    codeg = FakeCodeg()
    async with Client(create_mcp(context, lambda ip: codeg), raise_exceptions=True) as client:
        result = await client.call_tool("create_session", {"vm_id": 1, "prompt": "Run the tests"})

    assert result.is_error
    assert "/srv/work" in result.content[0].text  # type: ignore[union-attr]
    assert codeg.calls == []


@pytest.mark.anyio
async def test_create_session_reports_the_codeg_message(context: Context) -> None:
    codeg = FakeCodeg()
    request = httpx2.Request("POST", "http://192.168.0.254:3080/api/acp_connect")
    response = httpx2.Response(500, text='{"code":"task_execution_failed","message":"agent binary missing"}')
    codeg.connect_error = httpx2.HTTPStatusError("500", request=request, response=response)
    async with Client(create_mcp(context, lambda ip: codeg), raise_exceptions=True) as client:
        result = await client.call_tool("create_session", {"vm_id": 1, "prompt": "Run the tests"})

    assert result.is_error
    assert "agent binary missing" in result.content[0].text  # type: ignore[union-attr]


@pytest.mark.anyio
async def test_get_session_status(context: Context) -> None:
    codeg = FakeCodeg()
    async with Client(create_mcp(context, lambda ip: codeg), raise_exceptions=True) as client:
        working = await client.call_tool("get_session_status", {"vm_id": 1, "session_id": 11})
        finished = await client.call_tool("get_session_status", {"vm_id": 1, "session_id": 9})
        codeg.snapshots[11] = SessionSnapshot("ec456e7f", "prompting", 0, True)
        waiting = await client.call_tool("get_session_status", {"vm_id": 1, "session_id": 11})
        unknown = await client.call_tool("get_session_status", {"vm_id": 1, "session_id": 99})

    assert working.structured_content == {
        "status": "in_progress",
        "connection": "prompting",
        "message_count": 2,
        "pending_tool_calls": 2,
        "waiting_for_input": False,
        "idle": False,
        "updated_at": "2026-11-28T13:48:10.589121644Z",
    }
    assert finished.structured_content == {
        "status": "pending_review",
        "connection": None,
        "message_count": 2,
        "pending_tool_calls": 0,
        "waiting_for_input": False,
        "idle": True,
        "updated_at": "2026-11-25T23:34:06.590282515Z",
    }
    assert waiting.structured_content is not None
    assert (waiting.structured_content["waiting_for_input"], waiting.structured_content["idle"]) == (True, False)
    assert unknown.is_error
    assert "99" in unknown.content[0].text  # type: ignore[union-attr]


@pytest.mark.anyio
async def test_turn_ended_with_open_connection_is_idle(context: Context) -> None:
    codeg = FakeCodeg()
    codeg.conversations[1]["status"] = "pending_review"
    codeg.snapshots[11] = SessionSnapshot("ec456e7f", "connected", 0, False)
    async with Client(create_mcp(context, lambda ip: codeg), raise_exceptions=True) as client:
        result = await client.call_tool("get_session_status", {"vm_id": 1, "session_id": 11})

    assert result.structured_content is not None
    assert result.structured_content["idle"] is True


@pytest.mark.anyio
async def test_wait_for_session_returns_when_idle(context: Context) -> None:
    codeg = FakeCodeg()
    prompting = SessionSnapshot("ec456e7f", "prompting", 1, False)
    codeg.timeline = [("in_progress", prompting), ("in_progress", prompting), ("pending_review", None)]
    async with Client(create_mcp(context, lambda ip: codeg, poll_seconds=0.01), raise_exceptions=True) as client:
        result = await client.call_tool("wait_for_session", {"vm_id": 1, "session_id": 11})

    assert result.structured_content is not None
    assert (result.structured_content["idle"], result.structured_content["timed_out"]) == (True, False)
    assert codeg.reads == 3


@pytest.mark.anyio
async def test_wait_for_session_returns_when_waiting_for_input(context: Context) -> None:
    codeg = FakeCodeg()
    codeg.timeline = [
        ("in_progress", SessionSnapshot("ec456e7f", "prompting", 1, False)),
        ("in_progress", SessionSnapshot("ec456e7f", "prompting", 1, True)),
    ]
    async with Client(create_mcp(context, lambda ip: codeg, poll_seconds=0.01), raise_exceptions=True) as client:
        result = await client.call_tool("wait_for_session", {"vm_id": 1, "session_id": 11})

    assert result.structured_content is not None
    assert result.structured_content["waiting_for_input"] is True
    assert result.structured_content["timed_out"] is False


@pytest.mark.anyio
async def test_wait_for_session_times_out(context: Context) -> None:
    codeg = FakeCodeg()
    async with Client(create_mcp(context, lambda ip: codeg, poll_seconds=0.2), raise_exceptions=True) as client:
        result = await client.call_tool("wait_for_session", {"vm_id": 1, "session_id": 11, "timeout_seconds": 1})
        too_long = await client.call_tool("wait_for_session", {"vm_id": 1, "session_id": 11, "timeout_seconds": 900})

    assert result.structured_content is not None
    assert (result.structured_content["idle"], result.structured_content["timed_out"]) == (False, True)
    assert too_long.is_error
    assert "300" in too_long.content[0].text  # type: ignore[union-attr]


@pytest.mark.anyio
async def test_read_message(context: Context) -> None:
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        first = await client.call_tool("read_message", {"vm_id": 1, "session_id": 9, "index": 0})
        second = await client.call_tool("read_message", {"vm_id": 1, "session_id": 9, "index": 1})
        past = await client.call_tool("read_message", {"vm_id": 1, "session_id": 9, "index": 2})

    assert first.structured_content == {
        "message": {
            "index": 0,
            "role": "user",
            "blocks": [{"type": "text", "text": "Fix the mount"}],
            "timestamp": "t0",
        },
        "message_count": 2,
    }
    assert second.structured_content == {
        "message": {"index": 1, "role": "assistant", "blocks": [{"type": "text", "text": "Done"}], "timestamp": "t1"},
        "message_count": 2,
    }
    assert past.structured_content == {"message": None, "message_count": 2}


@pytest.mark.anyio
async def test_send_message_to_a_live_connection(context: Context) -> None:
    codeg = FakeCodeg()
    async with Client(create_mcp(context, lambda ip: codeg), raise_exceptions=True) as client:
        result = await client.call_tool("send_message", {"vm_id": 1, "session_id": 11, "text": "Now run the linter"})

    assert not result.is_error
    assert codeg.calls == [("prompt", ("ec456e7f", "Now run the linter", 1, 11))]


@pytest.mark.anyio
async def test_send_message_reconnects_a_conversation_without_connection(context: Context) -> None:
    codeg = FakeCodeg()
    async with Client(create_mcp(context, lambda ip: codeg), raise_exceptions=True) as client:
        await client.call_tool("send_message", {"vm_id": 1, "session_id": 9, "text": "Continue"})

    assert codeg.calls == [
        ("connect", ("claude_code", "/root/work", "bypassPermissions", {}, "64a20093-b088-4925-b6f4-38ab665e2330")),
        ("prompt", ("3e49debf", "Continue", 1, 9)),
    ]


@pytest.mark.anyio
async def test_set_session_options(context: Context) -> None:
    codeg = FakeCodeg()
    async with Client(create_mcp(context, lambda ip: codeg), raise_exceptions=True) as client:
        await client.call_tool("set_session_options", {"vm_id": 1, "session_id": 11, "model": "opus"})
        await client.call_tool(
            "set_session_options", {"vm_id": 1, "session_id": 11, "model": "sonnet", "effort": "low"}
        )

    assert codeg.calls == [
        ("set_config_option", ("ec456e7f", "model", "opus")),
        ("set_config_option", ("ec456e7f", "model", "sonnet")),
        ("set_config_option", ("ec456e7f", "effort", "low")),
    ]


@pytest.mark.anyio
async def test_set_session_options_rejects_bad_input(context: Context) -> None:
    codeg = FakeCodeg()
    async with Client(create_mcp(context, lambda ip: codeg), raise_exceptions=True) as client:
        turbo = await client.call_tool("set_session_options", {"vm_id": 1, "session_id": 11, "effort": "turbo"})
        empty = await client.call_tool("set_session_options", {"vm_id": 1, "session_id": 11})

    assert turbo.is_error
    assert "turbo" in turbo.content[0].text  # type: ignore[union-attr]
    assert "xhigh" in turbo.content[0].text  # type: ignore[union-attr]
    assert empty.is_error
    assert "model" in empty.content[0].text  # type: ignore[union-attr]
    assert "effort" in empty.content[0].text  # type: ignore[union-attr]
    assert codeg.calls == []


def test_mcp_endpoint_needs_the_bearer_token(database_path: str, tmp_path: Path) -> None:
    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        return []

    app = create_app(
        database_path,
        "/srv/vm-herd",
        f"{tmp_path}/workdir",
        FakeVmHerdFs(),
        FakeVmHerdVm(),
        fetch_statuses,
        ANSIBLE,
        lambda ip: FakeCodeg(),
        "mcp-secret",
        "http://192.168.0.3:3082",
        AllowedCommands("/nonexistent/config.yaml"),
    )
    initialize = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {"protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}},
    }
    accept = {"Accept": "application/json, text/event-stream"}
    with TestClient(app) as client:
        missing = client.post("/mcp", json=initialize, headers=accept)
        wrong = client.post("/mcp", json=initialize, headers=accept | {"Authorization": "Bearer other"})
        right = client.post("/mcp", json=initialize, headers=accept | {"Authorization": "Bearer mcp-secret"})

    assert missing.status_code == 401
    assert wrong.status_code == 401
    assert right.status_code == 200
    assert '"name":"vm-herd"' in right.text


def allow(context: Context, *entries: str, text: str | None = None) -> Path:
    if text is None:
        text = "organizations:\n  truenas:\n    title: TrueNAS\n    type: cattle\n    template: TrueNAS-*\n"
        text += "    dst: /dev/truenas\n"
        if entries:
            text += "allowed_commands:\n" + "".join(f"  - {entry}\n" for entry in entries)
    Path(context.allowed_commands.path).write_text(text)
    directory = Path(context.workdir) / "truenas" / "192.168.0.254"
    directory.mkdir(parents=True, exist_ok=True)
    return directory


@pytest.mark.anyio
async def test_run_command_runs_an_allowed_command(context: Context) -> None:
    allow(context, "echo *", "ls *")
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        echo = await client.call_tool(
            "run_command", {"organization": "truenas", "vm_name": "192.168.0.254", "command": ["echo", "hi"]}
        )
        failing = await client.call_tool(
            "run_command", {"organization": "truenas", "vm_name": "192.168.0.254", "command": ["ls", "missing"]}
        )

    assert echo.structured_content == {"returncode": 0, "stdout": "hi\n", "stderr": ""}
    assert not failing.is_error
    assert failing.structured_content is not None
    assert failing.structured_content["returncode"] == 2
    assert failing.structured_content["stdout"] == ""
    assert "missing" in failing.structured_content["stderr"]


@pytest.mark.anyio
async def test_run_command_rejects_unknown_names_and_empty_command(context: Context) -> None:
    allow(context, "gh")
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        organization = await client.call_tool(
            "run_command", {"organization": "nope", "vm_name": "x", "command": ["gh"]}
        )
        vm = await client.call_tool("run_command", {"organization": "truenas", "vm_name": "ghost", "command": ["gh"]})
        empty = await client.call_tool(
            "run_command", {"organization": "truenas", "vm_name": "192.168.0.254", "command": []}
        )

    assert organization.is_error
    assert "No organization named 'nope'" in organization.content[0].text  # type: ignore[union-attr]
    assert vm.is_error
    assert "No VM named 'ghost' in organization 'truenas'" in vm.content[0].text  # type: ignore[union-attr]
    assert empty.is_error
    assert "command" in empty.content[0].text  # type: ignore[union-attr]


@pytest.mark.parametrize(
    "command",
    [
        ["gh", "pr", "list", "--repo", "truenas/middleware", "--state", "closed"],
        ["gh", "pr", "list", "--repo", "evil/middleware"],
        ["gh", "pr", "view", "--web", "--repo", "truenas/middleware", "--comments"],
        ["gh", "pr", "list", "--repo truenas/middleware"],
        ["gh", "pr", "list", "--repo", "truenas/middleware"],
    ],
)
@pytest.mark.anyio
async def test_run_command_refuses_a_command_that_matches_no_mask(context: Context, command: list[str]) -> None:
    directory = allow(context, "echo pr list --repo truenas/*", "echo pr view * --repo iXsystems/* --comments")
    (directory / "sentinel").touch()
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        result = await client.call_tool(
            "run_command", {"organization": "truenas", "vm_name": "192.168.0.254", "command": command}
        )

    assert result.is_error
    assert result.content[0].text.endswith(  # type: ignore[union-attr]
        "Allowed commands:\necho pr list --repo truenas/*\necho pr view * --repo iXsystems/* --comments"
    )


@pytest.mark.anyio
async def test_run_command_matches_a_wildcard_inside_a_token(context: Context) -> None:
    allow(context, "echo pr view * --repo truenas/* --comments")
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        result = await client.call_tool(
            "run_command",
            {
                "organization": "truenas",
                "vm_name": "192.168.0.254",
                "command": ["echo", "pr", "view", "1234", "--repo", "truenas/middleware", "--comments"],
            },
        )

    assert result.structured_content == {
        "returncode": 0,
        "stdout": "pr view 1234 --repo truenas/middleware --comments\n",
        "stderr": "",
    }


@pytest.mark.anyio
async def test_run_command_with_empty_allowed_list(context: Context) -> None:
    allow(context)
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        result = await client.call_tool(
            "run_command", {"organization": "truenas", "vm_name": "192.168.0.254", "command": ["echo", "hi"]}
        )

    assert result.is_error
    assert "No command is allowed" in result.content[0].text  # type: ignore[union-attr]


@pytest.mark.anyio
async def test_run_command_resolves_cwd(context: Context) -> None:
    directory = allow(context, "pwd")
    (directory / "middleware").mkdir()
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        below = await client.call_tool(
            "run_command",
            {"organization": "truenas", "vm_name": "192.168.0.254", "command": ["pwd"], "cwd": "/root/work/middleware"},
        )
        omitted = await client.call_tool(
            "run_command", {"organization": "truenas", "vm_name": "192.168.0.254", "command": ["pwd"]}
        )
        outside = await client.call_tool(
            "run_command", {"organization": "truenas", "vm_name": "192.168.0.254", "command": ["pwd"], "cwd": "/etc"}
        )
        climbing = await client.call_tool(
            "run_command",
            {"organization": "truenas", "vm_name": "192.168.0.254", "command": ["pwd"], "cwd": "/root/work/../other"},
        )
        missing = await client.call_tool(
            "run_command",
            {"organization": "truenas", "vm_name": "192.168.0.254", "command": ["pwd"], "cwd": "/root/work/gone"},
        )

    assert below.structured_content == {"returncode": 0, "stdout": f"{directory}/middleware\n", "stderr": ""}
    assert omitted.structured_content == {"returncode": 0, "stdout": f"{directory}\n", "stderr": ""}
    assert outside.is_error
    assert "cwd must be /root/work or a path inside it" in outside.content[0].text  # type: ignore[union-attr]
    assert climbing.is_error
    assert "cwd must be /root/work or a path inside it" in climbing.content[0].text  # type: ignore[union-attr]
    assert missing.is_error
    assert "/root/work/gone does not exist" in missing.content[0].text  # type: ignore[union-attr]


@pytest.mark.anyio
async def test_run_command_kills_a_command_after_the_timeout(context: Context) -> None:
    allow(context, "sleep *")
    started = time.monotonic()
    async with Client(create_mcp(context, lambda ip: FakeCodeg(), timeout_seconds=1), raise_exceptions=True) as client:
        result = await client.call_tool(
            "run_command", {"organization": "truenas", "vm_name": "192.168.0.254", "command": ["sleep", "600"]}
        )

    assert result.is_error
    assert "sleep 600 did not finish in 1 seconds" in result.content[0].text  # type: ignore[union-attr]
    assert time.monotonic() - started < 5


@pytest.mark.anyio
async def test_run_command_rereads_a_changed_config(context: Context) -> None:
    allow(context, "echo *")
    async with Client(create_mcp(context, lambda ip: FakeCodeg()), raise_exceptions=True) as client:
        arguments = {"organization": "truenas", "vm_name": "192.168.0.254", "command": ["ls", "."]}
        before = await client.call_tool("run_command", arguments)
        allow(context, "echo *", "ls *")
        added = await client.call_tool("run_command", arguments)
        allow(context, "echo *")
        removed = await client.call_tool("run_command", arguments)
        allow(context, text='organizations: {}\nallowed_commands: [""]\n')
        invalid = await client.call_tool("run_command", arguments | {"command": ["echo", "hi"]})
        allow(context, "echo *")
        restored = await client.call_tool("run_command", arguments | {"command": ["echo", "hi"]})

    assert before.is_error
    assert added.structured_content == {"returncode": 0, "stdout": "", "stderr": ""}
    assert removed.is_error
    assert removed.content[0].text.endswith("Allowed commands:\necho *")  # type: ignore[union-attr]
    assert invalid.is_error
    assert "allowed_commands" in invalid.content[0].text  # type: ignore[union-attr]
    assert restored.structured_content == {"returncode": 0, "stdout": "hi\n", "stderr": ""}
