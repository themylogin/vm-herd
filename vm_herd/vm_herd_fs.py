from typing import Literal, TypedDict

import httpx2

from vm_herd.jsonrpc import JsonRpcClient

MountType = Literal["cattle", "pet"]


class OverlayJson(TypedDict):
    src: str
    directories: list[str]


class FallbackJson(TypedDict):
    src: str


class SquashJson(TypedDict):
    uid: int
    gid: int


class MountJson(TypedDict):
    type: MountType
    src: str | None
    overlay: OverlayJson | None
    fallback: FallbackJson | None
    dst: str
    squash: SquashJson | None


class BindJson(TypedDict):
    src: str
    dst: str


class VmHerdFs(JsonRpcClient):
    timeout = 30

    def __init__(self, url: str, http: httpx2.AsyncClient, uid: int, gid: int) -> None:
        super().__init__(url, http)
        self.squash: SquashJson = {"uid": uid, "gid": gid}

    async def mount(
        self,
        type: MountType,
        src: str,
        dst: str,
        overlay: OverlayJson | None = None,
        fallback: FallbackJson | None = None,
    ) -> None:
        params: dict[str, object] = {"type": type, "src": src, "dst": dst, "squash": self.squash}
        if overlay is not None:
            params["overlay"] = overlay
        if fallback is not None:
            params["fallback"] = fallback
        await self.call("mount", params)

    async def umount(self, dst: str) -> None:
        await self.call("umount", {"dst": dst})

    async def mounts(self) -> list[MountJson]:
        items: list[MountJson] = await self.call("mounts", {})
        return items

    async def bind(self, src: str, dst: str) -> None:
        await self.call("bind", {"src": src, "dst": dst})

    async def unbind(self, dst: str) -> None:
        await self.call("unbind", {"dst": dst})

    async def binds(self) -> list[BindJson]:
        items: list[BindJson] = await self.call("binds", {})
        return items
