from typing import Any, Literal, TypedDict

import httpx2

ConversationStatus = Literal["in_progress", "pending_review", "completed", "cancelled"]


class OpenedTab(TypedDict):
    conversation_id: int | None


class OpenedTabsSnapshot(TypedDict):
    items: list[OpenedTab]


class Conversation(TypedDict):
    id: int
    status: ConversationStatus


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

    async def open_tab_statuses(self) -> list[ConversationStatus]:
        tabs: OpenedTabsSnapshot = await self.call("list_opened_tabs", {})
        # Without includeChildren codeg hides delegate sub-sessions, and those can sit in open tabs.
        conversations: list[Conversation] = await self.call("list_all_conversations", {"includeChildren": True})
        status_by_id = {conversation["id"]: conversation["status"] for conversation in conversations}
        return [status_by_id[tab["conversation_id"]] for tab in tabs["items"] if tab["conversation_id"] in status_by_id]
