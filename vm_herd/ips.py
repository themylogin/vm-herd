import asyncio
import logging

import httpx2
from sqlalchemy import select

from vm_herd import provision
from vm_herd.context import Context, broadcast, vm_json
from vm_herd.jsonrpc import JsonRpcError
from vm_herd.models import Organization, Vm

logger = logging.getLogger(__name__)


async def resolve_once(context: Context) -> None:
    async with context.sessionmaker() as session:
        rows = await session.execute(
            select(Vm, Organization.name).join(Organization).where(Vm.id.in_(context.ip_pending))
        )
        for vm, organization_name in rows:
            machine = context.machine_name(organization_name, vm.name)
            try:
                ip = await context.vm.vm_ip(machine)
            except (JsonRpcError, httpx2.HTTPError) as error:
                logger.warning("vm-herd-vm vm_ip failed for %s: %r", machine, error)
                continue
            if ip is None:
                continue
            vm.ip = ip
            await session.commit()
            context.ip_pending.discard(vm.id)
            await broadcast(context, "vm_updated", vm_json(context, vm))
            if vm.provision_state is None:
                await provision.start(context, vm.id)


async def run(context: Context) -> None:
    while True:
        try:
            await resolve_once(context)
        except Exception:
            logger.exception("ip resolution failed")
        await asyncio.sleep(5)
