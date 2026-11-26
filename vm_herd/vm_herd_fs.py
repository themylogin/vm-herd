from typing import Literal, TypedDict

from vm_herd.jsonrpc import JsonRpcClient

MountType = Literal["cattle", "pet"]


class MountJson(TypedDict):
    type: MountType
    src: str | None
    dst: str


class VmHerdFs(JsonRpcClient):
    timeout = 30

    async def mount(self, type: MountType, src: str, dst: str) -> None:
        await self.call("mount", {"type": type, "src": src, "dst": dst})

    async def mounts(self) -> list[MountJson]:
        items: list[MountJson] = await self.call("mounts", {})
        return items
