from dataclasses import dataclass, field
import json
from typing import TypedDict

from jsonrpcserver import InvalidParams, Result, Success
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.websockets import WebSocket

from vm_herd.models import Organization, Vm


class OrganizationJson(TypedDict):
    id: int
    name: str
    title: str


class VmJson(TypedDict):
    id: int
    organization_id: int
    ip: str
    title: str
    busy: bool


@dataclass
class Context:
    sessionmaker: async_sessionmaker[AsyncSession]
    busy: dict[int, bool] = field(default_factory=dict)
    sockets: set[WebSocket] = field(default_factory=set)


def vm_json(context: Context, vm: Vm) -> VmJson:
    return {
        "id": vm.id,
        "organization_id": vm.organization_id,
        "ip": vm.ip,
        "title": vm.title,
        "busy": context.busy.get(vm.id, False),
    }


async def broadcast(context: Context, vm: VmJson) -> None:
    message = json.dumps({"jsonrpc": "2.0", "method": "vm_updated", "params": vm})
    for socket in list(context.sockets):
        await socket.send_text(message)


async def list_organizations(context: Context) -> Result:
    async with context.sessionmaker() as session:
        organizations = await session.scalars(select(Organization).order_by(Organization.order, Organization.id))
        result: list[OrganizationJson] = [
            {"id": organization.id, "name": organization.name, "title": organization.title}
            for organization in organizations
        ]
        return Success(result)


async def list_vms(context: Context) -> Result:
    async with context.sessionmaker() as session:
        vms = await session.scalars(select(Vm).order_by(Vm.id))
        return Success([vm_json(context, vm) for vm in vms])


async def rename_vm(context: Context, id: int, title: str) -> Result:
    async with context.sessionmaker() as session:
        vm = await session.get(Vm, id)
        if vm is None:
            return InvalidParams(f"No VM with id {id}")
        vm.title = title
        await session.commit()
    await broadcast(context, vm_json(context, vm))
    return Success(None)
