from typing import Any, Literal, TypedDict

import httpx2

MountType = Literal["cattle", "pet"]


class MountJson(TypedDict):
    type: MountType
    src: str | None
    dst: str


class VmHerdFsError(Exception):
    pass


class VmHerdFs:
    def __init__(self, url: str, http: httpx2.AsyncClient) -> None:
        self.url = url
        self.http = http

    async def call(self, method: str, params: dict[str, Any]) -> Any:
        response = await self.http.post(
            f"{self.url}/api",
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
            timeout=30,
        )
        response.raise_for_status()
        body = response.json()
        if "error" in body:
            raise VmHerdFsError(body["error"]["message"])
        return body["result"]

    async def mount(self, type: MountType, src: str, dst: str) -> None:
        await self.call("mount", {"type": type, "src": src, "dst": dst})

    async def mounts(self) -> list[MountJson]:
        items: list[MountJson] = await self.call("mounts", {})
        return items
