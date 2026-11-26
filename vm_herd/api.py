from dataclasses import dataclass, field
import json
import os
from typing import TypedDict

import httpx2
from jsonrpcserver import Error, InvalidParams, Result, Success
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.websockets import WebSocket

from vm_herd.jsonrpc import JsonRpcError
from vm_herd.models import Organization, Vm
from vm_herd.templates import templates_of
from vm_herd.vm_herd_fs import VmHerdFs
from vm_herd.vm_herd_vm import MachineJson, VmHerdVm


class OrganizationJson(TypedDict):
    id: int
    name: str
    title: str
    type: str
    template: str


class TemplateJson(TypedDict):
    name: str
    cpus: int
    memory: int
    disks: int
    disk_size: int


class VmJson(TypedDict):
    id: int
    organization_id: int
    name: str
    ip: str | None
    title: str
    busy: bool
    mounted: bool
    running: bool


@dataclass
class Context:
    sessionmaker: async_sessionmaker[AsyncSession]
    data_dir: str
    workdir: str
    fs: VmHerdFs
    vm: VmHerdVm
    busy: dict[int, bool] = field(default_factory=dict)
    mounted: dict[int, int] = field(default_factory=dict)
    running: dict[int, bool] = field(default_factory=dict)
    sockets: set[WebSocket] = field(default_factory=set)

    def vm_dir(self, organization_name: str, vm_name: str) -> str:
        return f"{self.data_dir}/workdir/{organization_name}/{vm_name}"

    def machine_name(self, organization_name: str, vm_name: str) -> str:
        return f"{organization_name}-{vm_name}"


def vm_json(context: Context, vm: Vm) -> VmJson:
    return {
        "id": vm.id,
        "organization_id": vm.organization_id,
        "name": vm.name,
        "ip": vm.ip,
        "title": vm.title,
        "busy": context.busy.get(vm.id, False),
        "mounted": context.mounted.get(vm.organization_id) == vm.id,
        "running": context.running.get(vm.id, False),
    }


async def apply_states(context: Context, items: list[MachineJson]) -> list[Vm]:
    running_by_machine = {item["name"]: item["state"] == "running" for item in items}
    changed = []
    async with context.sessionmaker() as session:
        rows = await session.execute(select(Vm, Organization.name).join(Organization))
        for vm, organization_name in rows:
            running = running_by_machine.get(context.machine_name(organization_name, vm.name), False)
            if context.running.get(vm.id, False) != running:
                changed.append(vm)
            context.running[vm.id] = running
            if not running:
                context.busy.pop(vm.id, None)
    return changed


async def broadcast(context: Context, method: str, vm: VmJson) -> None:
    message = json.dumps({"jsonrpc": "2.0", "method": method, "params": vm})
    for socket in list(context.sockets):
        await socket.send_text(message)


async def list_organizations(context: Context) -> Result:
    async with context.sessionmaker() as session:
        organizations = await session.scalars(select(Organization).order_by(Organization.order, Organization.id))
        result: list[OrganizationJson] = [
            {
                "id": organization.id,
                "name": organization.name,
                "title": organization.title,
                "type": organization.type,
                "template": organization.template,
            }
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
    await broadcast(context, "vm_updated", vm_json(context, vm))
    return Success(None)


async def list_templates(context: Context, organization_id: int) -> Result:
    async with context.sessionmaker() as session:
        organization = await session.get(Organization, organization_id)
        if organization is None:
            return InvalidParams(f"No organization with id {organization_id}")
    try:
        templates = await templates_of(context.vm, organization)
    except (JsonRpcError, httpx2.HTTPError) as error:
        return Error(-32000, str(error))
    result: list[TemplateJson] = [
        {
            "name": name,
            "cpus": template.vm.cpus,
            "memory": template.vm.memory,
            "disks": template.vm.disks,
            "disk_size": template.vm.disk_size,
        }
        for name, template in templates.items()
    ]
    return Success(result)


async def create_vm(
    context: Context,
    organization_id: int,
    name: str,
    template: str,
    cpus: int,
    memory: int,
    disks: int,
    disk_size: int,
) -> Result:
    if not name or "/" in name or "\0" in name or name in (".", ".."):
        return Error(-32602, f"Invalid VM name {name!r}")
    async with context.sessionmaker() as session:
        organization = await session.get(Organization, organization_id)
        if organization is None:
            return Error(-32602, f"No organization with id {organization_id}")
    try:
        templates = await templates_of(context.vm, organization)
    except (JsonRpcError, httpx2.HTTPError) as error:
        return Error(-32000, str(error))
    if template not in templates:
        return Error(-32602, f"Unknown template {template!r} for organization {organization.name!r}")
    block = templates[template].vm
    directory = f"{context.workdir}/{organization.name}/{name}"
    async with context.sessionmaker() as session:
        vm = Vm(organization_id=organization_id, name=name, ip=None, title=name)
        session.add(vm)
        try:
            await session.flush()
        except IntegrityError:
            return Error(-32602, f"VM {name!r} exists in organization {organization_id}")
        try:
            os.makedirs(directory)
        except OSError as error:
            return Error(-32000, str(error))
        await session.commit()
    try:
        await context.vm.create_vm(
            context.machine_name(organization.name, name),
            template,
            block.os_type,
            cpus,
            memory,
            disks,
            disk_size,
            block.bridge_adapter,
            block.efi,
        )
    except (JsonRpcError, httpx2.HTTPError) as error:
        async with context.sessionmaker() as session:
            await session.execute(delete(Vm).where(Vm.id == vm.id))
            await session.commit()
        os.rmdir(directory)
        return Error(-32000, str(error))
    await broadcast(context, "vm_created", vm_json(context, vm))
    if organization.type == "pet":
        try:
            await context.fs.mount("pet", context.vm_dir(organization.name, name), organization.dst.replace("%s", name))
        except (JsonRpcError, httpx2.HTTPError) as error:
            return Error(-32000, str(error))
    return Success(vm_json(context, vm))


async def mount_vm(context: Context, id: int) -> Result:
    async with context.sessionmaker() as session:
        vm = await session.get(Vm, id)
        if vm is None:
            return Error(-32602, f"No VM with id {id}")
        organization = await session.get_one(Organization, vm.organization_id)
        if organization.type != "cattle":
            return Error(-32602, f"VM {vm.name!r} is a pet; pets are mounted on creation")
        previous = await session.get(Vm, context.mounted.get(organization.id, 0))
    try:
        await context.fs.mount("cattle", context.vm_dir(organization.name, vm.name), organization.dst)
    except (JsonRpcError, httpx2.HTTPError) as error:
        return Error(-32000, str(error))
    context.mounted[organization.id] = vm.id
    if previous is not None and previous.id != vm.id:
        await broadcast(context, "vm_updated", vm_json(context, previous))
    await broadcast(context, "vm_updated", vm_json(context, vm))
    return Success(None)


async def start_vm(context: Context, id: int) -> Result:
    async with context.sessionmaker() as session:
        vm = await session.get(Vm, id)
        if vm is None:
            return InvalidParams(f"No VM with id {id}")
        organization = await session.get_one(Organization, vm.organization_id)
    try:
        await context.vm.start_vm(context.machine_name(organization.name, vm.name))
    except (JsonRpcError, httpx2.HTTPError) as error:
        return Error(-32000, str(error))
    context.running[vm.id] = True
    await broadcast(context, "vm_updated", vm_json(context, vm))
    return Success(None)


async def stop_vm(context: Context, id: int) -> Result:
    async with context.sessionmaker() as session:
        vm = await session.get(Vm, id)
        if vm is None:
            return InvalidParams(f"No VM with id {id}")
        organization = await session.get_one(Organization, vm.organization_id)
    try:
        await context.vm.stop_vm(context.machine_name(organization.name, vm.name))
    except (JsonRpcError, httpx2.HTTPError) as error:
        return Error(-32000, str(error))
    context.running[vm.id] = False
    context.busy.pop(vm.id, None)
    await broadcast(context, "vm_updated", vm_json(context, vm))
    return Success(None)


async def refresh_vms(context: Context) -> Result:
    try:
        items = await context.vm.list_vms()
    except (JsonRpcError, httpx2.HTTPError) as error:
        return Error(-32000, str(error))
    for vm in await apply_states(context, items):
        await broadcast(context, "vm_updated", vm_json(context, vm))
    return Success(None)
