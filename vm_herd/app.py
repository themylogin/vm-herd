import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from jsonrpcserver import async_dispatch
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.applications import Starlette
from starlette.routing import WebSocketRoute
from starlette.websockets import WebSocket

from vm_herd import activity, api, ips, machines, mounts, provision
from vm_herd.context import AnsibleConfig, Context
from vm_herd.vm_herd_fs import VmHerdFs
from vm_herd.vm_herd_vm import VmHerdVm


def create_app(
    database_path: str,
    data_dir: str,
    workdir: str,
    fs: VmHerdFs,
    vm: VmHerdVm,
    fetch_statuses: activity.FetchStatuses,
    ansible: AnsibleConfig,
) -> Starlette:
    engine = create_async_engine(f"sqlite+aiosqlite:///{database_path}")
    context = Context(async_sessionmaker(engine, expire_on_commit=False), data_dir, workdir, fs, vm, ansible)

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        await provision.fail_interrupted(context)
        await mounts.load_mounted(context)
        await machines.load_running(context)
        async with asyncio.TaskGroup() as tasks:
            poller = tasks.create_task(activity.run(context, fetch_statuses))
            resolver = tasks.create_task(ips.run(context))
            yield
            poller.cancel()
            resolver.cancel()
            for task in list(context.provisions.values()):
                task.cancel()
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
                        "activate_organization": api.activate_organization,
                        "activate_vm": api.activate_vm,
                        "list_vms": api.list_vms,
                        "reorder_organizations": api.reorder_organizations,
                        "reorder_vms": api.reorder_vms,
                        "rename_vm": api.rename_vm,
                        "list_templates": api.list_templates,
                        "create_vm": api.create_vm,
                        "mount_vm": api.mount_vm,
                        "start_vm": api.start_vm,
                        "stop_vm": api.stop_vm,
                        "delete_vm": api.delete_vm,
                        "refresh_vms": api.refresh_vms,
                        "provision_vm": api.provision_vm,
                        "provision_output": api.provision_output,
                    },
                    context=context,
                )
                if response:
                    await websocket.send_text(response)
        finally:
            context.sockets.discard(websocket)

    return Starlette(routes=[WebSocketRoute("/rpc", rpc)], lifespan=lifespan)
