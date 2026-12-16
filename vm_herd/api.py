import asyncio
import json
import logging
import os
import shutil
from typing import TypedDict

import httpx2
from jsonrpcserver import Error, InvalidParams, Result, Success
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError

from vm_herd import machines, provision
from vm_herd.context import Context, broadcast, vm_json
from vm_herd.jsonrpc import JsonRpcError
from vm_herd.models import Organization, Vm
from vm_herd.organizations import SharedOverlayJson, StoredOverlayJson
from vm_herd.templates import templates_of
from vm_herd.vm_herd_fs import FallbackJson, OverlayJson

logger = logging.getLogger(__name__)


class OrganizationJson(TypedDict):
    id: int
    name: str
    title: str
    type: str
    template: str
    active: bool
    active_vm_id: int | None


class ControlStateJson(TypedDict):
    url: str
    busy: bool


class TemplateJson(TypedDict):
    name: str
    cpus: int
    memory: int
    disks: int
    disk_size: int


async def list_organizations(context: Context) -> Result:
    async with context.sessionmaker() as session:
        organizations = await session.scalars(select(Organization).order_by(Organization.order, Organization.id))
        active_vm_ids = dict((await session.execute(select(Vm.organization_id, Vm.id).where(Vm.active))).all())
        result: list[OrganizationJson] = [
            {
                "id": organization.id,
                "name": organization.name,
                "title": organization.title,
                "type": organization.type,
                "template": organization.template,
                "active": organization.active,
                "active_vm_id": active_vm_ids.get(organization.id),
            }
            for organization in organizations
        ]
        return Success(result)


async def activate_organization(context: Context, id: int) -> Result:
    async with context.sessionmaker() as session:
        if await session.get(Organization, id) is None:
            return InvalidParams(f"No organization with id {id}")
        await session.execute(update(Organization).values(active=False))
        await session.execute(update(Organization).where(Organization.id == id).values(active=True))
        await session.commit()
    return Success(None)


async def activate_vm(context: Context, id: int) -> Result:
    async with context.sessionmaker() as session:
        vm = await session.get(Vm, id)
        if vm is None:
            return InvalidParams(f"No VM with id {id}")
        await session.execute(update(Vm).where(Vm.organization_id == vm.organization_id).values(active=False))
        await session.execute(update(Vm).where(Vm.id == id).values(active=True))
        await session.commit()
    return Success(None)


async def get_control(context: Context) -> Result:
    control: ControlStateJson = {"url": context.control_url, "busy": context.control_busy}
    return Success(control)


async def list_vms(context: Context) -> Result:
    if machines.states_stale(context):
        try:
            await machines.refresh(context)
        except (JsonRpcError, httpx2.HTTPError) as error:
            logger.warning("vm-herd-vm list_vms failed: %r", error)
    async with context.sessionmaker() as session:
        vms = await session.scalars(select(Vm).order_by(Vm.order, Vm.id))
        return Success([vm_json(context, vm) for vm in vms])


async def reorder_organizations(context: Context, ids: list[int]) -> Result:
    async with context.sessionmaker() as session:
        organizations = {organization.id: organization for organization in await session.scalars(select(Organization))}
        if len(ids) != len(organizations) or set(ids) != set(organizations):
            return InvalidParams(f"ids must list each of the organizations {sorted(organizations)} once")
        for order, id in enumerate(ids):
            organizations[id].order = order
        await session.commit()
    await broadcast(context, "organizations_reordered", {"ids": ids})
    return Success(None)


async def reorder_vms(context: Context, organization_id: int, ids: list[int]) -> Result:
    async with context.sessionmaker() as session:
        if await session.get(Organization, organization_id) is None:
            return InvalidParams(f"No organization with id {organization_id}")
        vms = {vm.id: vm for vm in await session.scalars(select(Vm).where(Vm.organization_id == organization_id))}
        if len(ids) != len(vms) or set(ids) != set(vms):
            return InvalidParams(f"ids must list each of the VMs {sorted(vms)} once")
        for order, id in enumerate(ids):
            vms[id].order = order
        await session.commit()
    await broadcast(context, "vms_reordered", {"organization_id": organization_id, "ids": ids})
    return Success(None)


async def rename_vm(context: Context, id: int, title: str) -> Result:
    async with context.sessionmaker() as session:
        vm = await session.get(Vm, id)
        if vm is None:
            return InvalidParams(f"No VM with id {id}")
        organization = await session.get_one(Organization, vm.organization_id)
        if organization.type == "pet":
            return InvalidParams(f"VM {vm.name!r} is a pet; its title is its name")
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
        order = await session.scalar(
            select(func.coalesce(func.max(Vm.order) + 1, 0)).where(Vm.organization_id == organization_id)
        )
        vm = Vm(
            organization_id=organization_id,
            name=name,
            ip=None,
            title=name,
            template=template,
            order=order,
            workdir=templates[template].workdir,
            provision_output="",
        )
        session.add(vm)
        try:
            await session.flush()
        except IntegrityError:
            return Error(-32602, f"VM {name!r} exists in organization {organization_id}")
        try:
            os.makedirs(directory)
            for path in (context.workdir, f"{context.workdir}/{organization.name}", directory):
                os.chown(path, context.fs.squash["uid"], context.fs.squash["gid"])
        except OSError as error:
            return Error(-32000, str(error))
        await session.commit()
    shared: SharedOverlayJson | None = None
    if organization.overlay is not None:
        stored: StoredOverlayJson = json.loads(organization.overlay)
        shared = stored["shared"]
    bound = False
    try:
        if shared is not None:
            await context.fs.bind(shared["src"], context.vm_dir(organization.name, name))
            bound = True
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
        try:
            if bound:
                await context.fs.unbind(context.vm_dir(organization.name, name))
            os.rmdir(directory)
        except (JsonRpcError, httpx2.HTTPError) as unbind_error:
            logger.warning("vm-herd-fs unbind failed, %s stays: %r", directory, unbind_error)
        return Error(-32000, str(error))
    await broadcast(context, "vm_created", vm_json(context, vm))
    if organization.type == "pet":
        try:
            await context.fs.mount("pet", context.vm_dir(organization.name, name), organization.dst.replace("%s", name))
        except (JsonRpcError, httpx2.HTTPError) as error:
            return Error(-32000, str(error))
    try:
        await context.vm.start_vm(context.machine_name(organization.name, name))
    except (JsonRpcError, httpx2.HTTPError) as error:
        return Error(-32000, str(error))
    context.running[vm.id] = True
    context.ip_pending.add(vm.id)
    await broadcast(context, "vm_updated", vm_json(context, vm))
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
    overlay: OverlayJson | None = None
    fallback: FallbackJson | None = None
    if organization.overlay is not None:
        stored: StoredOverlayJson = json.loads(organization.overlay)
        overlay = stored["individual"]
        fallback = stored["fallback"]
    try:
        await context.fs.mount(
            "cattle", context.vm_dir(organization.name, vm.name), organization.dst, overlay, fallback
        )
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
    context.ip_pending.add(vm.id)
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
    context.reachable.pop(vm.id, None)
    context.ip_pending.discard(vm.id)
    await broadcast(context, "vm_updated", vm_json(context, vm))
    return Success(None)


async def delete_vm(context: Context, id: int) -> Result:
    async with context.sessionmaker() as session:
        vm = await session.get(Vm, id)
        if vm is None:
            return Success(None)
        organization = await session.get_one(Organization, vm.organization_id)
    provision_run = context.provisions.pop(id, None)
    if provision_run is not None:
        provision_run.cancel()
        await asyncio.wait([provision_run])
    try:
        await context.vm.destroy_vm(context.machine_name(organization.name, vm.name))
    except JsonRpcError as error:
        if error.code != -32602:
            return Error(-32000, str(error))
    except httpx2.HTTPError as error:
        return Error(-32000, str(error))
    context.running.pop(id, None)
    context.busy.pop(id, None)
    context.reachable.pop(id, None)
    context.ip_pending.discard(id)
    await broadcast(context, "vm_updated", vm_json(context, vm))
    src = context.vm_dir(organization.name, vm.name)
    dst = organization.dst
    if organization.type == "pet":
        dst = dst.replace("%s", vm.name)
    try:
        for item in await context.fs.mounts():
            if item["dst"] == dst and item["src"] == src:
                await context.fs.umount(dst)
    except (JsonRpcError, httpx2.HTTPError) as error:
        return Error(-32000, str(error))
    if context.mounted.get(organization.id) == id:
        del context.mounted[organization.id]
        await broadcast(context, "vm_updated", vm_json(context, vm))
    try:
        for bind in await context.fs.binds():
            if bind["dst"] == src:
                await context.fs.unbind(src)
    except (JsonRpcError, httpx2.HTTPError) as error:
        return Error(-32000, str(error))
    if organization.type == "cattle":
        try:
            await asyncio.to_thread(shutil.rmtree, f"{context.workdir}/{organization.name}/{vm.name}")
        except FileNotFoundError:
            pass
        except OSError as error:
            return Error(-32000, str(error))
    async with context.sessionmaker() as session:
        await session.execute(delete(Vm).where(Vm.id == id))
        await session.commit()
    await broadcast(context, "vm_deleted", {"id": id})
    return Success(None)


async def refresh_vms(context: Context) -> Result:
    try:
        await machines.refresh(context)
    except (JsonRpcError, httpx2.HTTPError) as error:
        return Error(-32000, str(error))
    return Success(None)


async def provision_vm(context: Context, id: int) -> Result:
    async with context.sessionmaker() as session:
        vm = await session.get(Vm, id)
        if vm is None:
            return InvalidParams(f"No VM with id {id}")
    if vm.ip is None:
        return Error(-32000, f"VM {vm.name!r} has no IP")
    if vm.provision_state == "running":
        return Error(-32000, f"VM {vm.name!r} has a running provision")
    await provision.start(context, id)
    return Success(None)


async def provision_output(context: Context, id: int) -> Result:
    async with context.sessionmaker() as session:
        output = await session.scalar(select(Vm.provision_output).where(Vm.id == id))
    if output is None:
        return InvalidParams(f"No VM with id {id}")
    return Success(output)
