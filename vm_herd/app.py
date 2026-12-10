import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
import hmac

from jsonrpcserver import async_dispatch
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from starlette.applications import Starlette
from starlette.datastructures import Headers
from starlette.responses import PlainTextResponse
from starlette.routing import Mount, WebSocketRoute
from starlette.types import Receive, Scope, Send
from starlette.websockets import WebSocket, WebSocketDisconnect, WebSocketDisconnected

from vm_herd import activity, api, ips, machines, mounts, provision
from vm_herd.codeg import Codeg
from vm_herd.context import AnsibleConfig, Context
from vm_herd.mcp import create_mcp
from vm_herd.organizations import LiveConfig
from vm_herd.vm_herd_fs import VmHerdFs
from vm_herd.vm_herd_vm import VmHerdVm


def create_app(
    database_path: str,
    data_dir: str,
    workdir: str,
    fs: VmHerdFs,
    vm: VmHerdVm,
    fetch_activity: activity.FetchActivity,
    ansible: AnsibleConfig,
    codeg_for: Callable[[str], Codeg],
    mcp_bearer: str,
    control_url: str,
    config: LiveConfig,
    known_hosts: str,
) -> Starlette:
    engine = create_async_engine(f"sqlite+aiosqlite:///{database_path}")
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    context = Context(sessionmaker, data_dir, workdir, fs, vm, ansible, control_url, config, known_hosts)
    mcp = create_mcp(context, codeg_for)
    # nginx sits in front and clients reach it by IP, so a Host allowlist would only reject them.
    mcp_app = mcp.streamable_http_app(
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False)
    )

    async def authorized_mcp(scope: Scope, receive: Receive, send: Send) -> None:
        authorization = Headers(scope=scope).get("authorization", "")
        if not hmac.compare_digest(authorization.encode(), f"Bearer {mcp_bearer}".encode()):
            await PlainTextResponse("Unauthorized", status_code=401)(scope, receive, send)
            return
        await mcp_app(scope, receive, send)

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        await provision.fail_interrupted(context)
        await mounts.load_mounted(context)
        await machines.load_running(context)
        async with mcp.session_manager.run(), asyncio.TaskGroup() as tasks:
            poller = tasks.create_task(activity.run(context, fetch_activity))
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
                        "get_control": api.get_control,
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
                    try:
                        await websocket.send_text(response)
                    except (WebSocketDisconnect, WebSocketDisconnected):
                        break
        finally:
            context.sockets.discard(websocket)

    return Starlette(routes=[WebSocketRoute("/rpc", rpc), Mount("/", app=authorized_mcp)], lifespan=lifespan)
