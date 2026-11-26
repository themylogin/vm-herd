import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from jsonrpcserver import async_dispatch
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.applications import Starlette
from starlette.routing import WebSocketRoute
from starlette.websockets import WebSocket

from vm_herd import activity, api, machines, mounts
from vm_herd.vm_herd_fs import VmHerdFs
from vm_herd.vm_herd_vm import VmHerdVm


def create_app(
    database_path: str,
    data_dir: str,
    workdir: str,
    fs: VmHerdFs,
    vm: VmHerdVm,
    fetch_statuses: activity.FetchStatuses,
) -> Starlette:
    engine = create_async_engine(f"sqlite+aiosqlite:///{database_path}")
    context = api.Context(async_sessionmaker(engine, expire_on_commit=False), data_dir, workdir, fs, vm)

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        await mounts.load_mounted(context)
        await machines.load_running(context)
        async with asyncio.TaskGroup() as tasks:
            poller = tasks.create_task(activity.run(context, fetch_statuses))
            yield
            poller.cancel()
        await engine.dispose()

    async def rpc(websocket: WebSocket) -> None:
        await websocket.accept()
        context.sockets.add(websocket)
        try:
            async for request in websocket.iter_text():
                response = await async_dispatch(
                    request,
                    methods={
                        "list_organizations": api.list_organizations,
                        "list_vms": api.list_vms,
                        "rename_vm": api.rename_vm,
                        "list_templates": api.list_templates,
                        "create_vm": api.create_vm,
                        "mount_vm": api.mount_vm,
                        "start_vm": api.start_vm,
                        "stop_vm": api.stop_vm,
                        "refresh_vms": api.refresh_vms,
                    },
                    context=context,
                )
                if response:
                    await websocket.send_text(response)
        finally:
            context.sockets.discard(websocket)

    return Starlette(routes=[WebSocketRoute("/rpc", rpc)], lifespan=lifespan)
