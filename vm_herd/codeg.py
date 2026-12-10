import asyncio
from dataclasses import dataclass
from typing import Any, Literal, NotRequired, TypedDict

import httpx2

ConversationStatus = Literal["in_progress", "pending_review", "completed", "cancelled"]


class TabSaveRefused(Exception):
    pass


class OpenedTab(TypedDict):
    id: int
    folder_id: int
    conversation_id: int | None
    agent_type: str
    position: int
    is_active: bool
    is_pinned: bool


class OpenedTabsSnapshot(TypedDict):
    items: list[OpenedTab]
    version: int


class SavedTabs(TypedDict):
    accepted: bool


class Conversation(TypedDict):
    id: int
    folder_id: int
    title: str
    status: ConversationStatus
    agent_type: str
    external_id: str
    created_at: str
    updated_at: str


class Folder(TypedDict):
    id: int
    path: str


class ToolCall(TypedDict):
    status: str


class AsyncTask(TypedDict):
    task_id: str
    task_type: str
    state: str


class Snapshot(TypedDict):
    connection_id: str
    conversation_id: int | None
    folder_id: int | None
    status: str
    pending_permission: object | None
    active_tool_calls: list[ToolCall]
    # codeg 0.42.0 omits the field while the session has no background tasks.
    async_tasks: NotRequired[list[AsyncTask]]


class Turn(TypedDict):
    id: str
    role: str
    blocks: list[dict[str, object]]
    timestamp: str


class TurnsPage(TypedDict):
    turns: list[Turn]
    turns_offset: int
    turns_total: int


@dataclass(frozen=True)
class SessionSnapshot:
    connection_id: str
    status: str
    pending_tool_calls: int
    waiting_for_permission: bool
    running_background_tasks: int


@dataclass(frozen=True)
class TabActivity:
    status: ConversationStatus
    running_background_tasks: int


@dataclass(frozen=True)
class TurnAt:
    turn: Turn | None
    total: int


class Codeg:
    def __init__(self, ip: str, token: str, http: httpx2.AsyncClient) -> None:
        self.ip = ip
        self.token = token
        self.http = http

    async def call(self, method: str, params: dict[str, Any]) -> Any:
        response = await self.http.post(
            f"http://{self.ip}:3080/api/{method}",
            json=params,
            headers={"Authorization": f"Bearer {self.token}"},
            timeout=2,
        )
        response.raise_for_status()
        return response.json()

    async def open_tab_conversations(self) -> list[Conversation]:
        tabs: OpenedTabsSnapshot = await self.call("list_opened_tabs", {})
        # Without includeChildren codeg hides delegate sub-sessions, and those can sit in open tabs.
        conversations: list[Conversation] = await self.call("list_all_conversations", {"includeChildren": True})
        by_id = {conversation["id"]: conversation for conversation in conversations}
        return [by_id[tab["conversation_id"]] for tab in tabs["items"] if tab["conversation_id"] in by_id]

    async def open_tab_activity(self) -> list[TabActivity]:
        conversations = await self.open_tab_conversations()
        snapshots = await asyncio.gather(
            *(self.snapshot_by_conversation(conversation["id"]) for conversation in conversations)
        )
        activity = []
        for conversation, snapshot in zip(conversations, snapshots):
            running_background_tasks = 0
            if snapshot is not None:
                running_background_tasks = snapshot.running_background_tasks
            activity.append(TabActivity(conversation["status"], running_background_tasks))
        return activity

    async def open_tab(self, folder_id: int, conversation_id: int) -> None:
        for _ in range(5):
            tabs: OpenedTabsSnapshot = await self.call("list_opened_tabs", {})
            # codeg gives every saved tab a new id, so a new tab can carry any id.
            tab: OpenedTab = {
                "id": 0,
                "folder_id": folder_id,
                "conversation_id": conversation_id,
                "agent_type": "claude_code",
                "position": len(tabs["items"]),
                "is_active": False,
                "is_pinned": False,
            }
            # The save replaces all tabs. codeg refuses it when a browser saved its tabs after our read.
            saved: SavedTabs = await self.call(
                "save_opened_tabs",
                {"expectedVersion": tabs["version"], "origin": "vm-herd", "items": [*tabs["items"], tab]},
            )
            if saved["accepted"]:
                return
        raise TabSaveRefused(f"codeg on {self.ip} refused the tab save 5 times")

    async def list_conversations(self) -> list[Conversation]:
        conversations: list[Conversation] = await self.call("list_all_conversations", {})
        return conversations

    async def folder(self, path: str) -> int | None:
        folders: list[Folder] = await self.call("list_open_folder_details", {})
        return next((folder["id"] for folder in folders if folder["path"] == path), None)

    async def connect(
        self, agent_type: str, working_dir: str, mode: str, config_values: dict[str, str], session_id: str | None = None
    ) -> str:
        connection_id: str = await self.call(
            "acp_connect",
            {
                "agentType": agent_type,
                "workingDir": working_dir,
                "sessionId": session_id,
                "preferredModeId": mode,
                "preferredConfigValues": config_values,
            },
        )
        return connection_id

    async def prompt(self, connection_id: str, text: str, folder_id: int, conversation_id: int | None = None) -> None:
        params: dict[str, Any] = {
            "connectionId": connection_id,
            "blocks": [{"type": "text", "text": text}],
            "folderId": folder_id,
        }
        if conversation_id is not None:
            params["conversationId"] = conversation_id
        await self.call("acp_prompt", params)

    async def conversation_of(self, connection_id: str) -> int | None:
        snapshot: Snapshot = await self.call("acp_get_session_snapshot", {"connectionId": connection_id})
        return snapshot["conversation_id"]

    async def snapshot_by_conversation(self, conversation_id: int) -> SessionSnapshot | None:
        snapshot: Snapshot | None = await self.call(
            "acp_get_session_snapshot_by_conversation", {"conversationId": conversation_id}
        )
        if snapshot is None:
            return None
        return SessionSnapshot(
            snapshot["connection_id"],
            snapshot["status"],
            sum(call["status"] != "completed" for call in snapshot["active_tool_calls"]),
            snapshot["pending_permission"] is not None,
            sum(task["state"] == "running" for task in snapshot.get("async_tasks", [])),
        )

    async def set_config_option(self, connection_id: str, config_id: str, value_id: str) -> None:
        await self.call(
            "acp_set_config_option", {"connectionId": connection_id, "configId": config_id, "valueId": value_id}
        )

    async def turn(self, conversation_id: int, folder_id: int, index: int) -> TurnAt:
        # codeg returns the page that ends at beforeIndex, widened back to the previous user turn.
        page: TurnsPage = await self.call(
            "get_folder_conversation_turns",
            {"conversationId": conversation_id, "folderId": folder_id, "beforeIndex": index + 1, "limit": 1},
        )
        if page["turns"] and page["turns_offset"] + len(page["turns"]) == index + 1:
            return TurnAt(page["turns"][-1], page["turns_total"])
        return TurnAt(None, page["turns_total"])

    async def turn_count(self, conversation_id: int, folder_id: int) -> int:
        page: TurnsPage = await self.call(
            "get_folder_conversation_turns",
            {"conversationId": conversation_id, "folderId": folder_id, "beforeIndex": 0, "limit": 1},
        )
        return page["turns_total"]
