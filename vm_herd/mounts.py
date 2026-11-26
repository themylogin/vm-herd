import logging

import httpx2
from sqlalchemy import select

from vm_herd.context import Context
from vm_herd.jsonrpc import JsonRpcError
from vm_herd.models import Organization, Vm

logger = logging.getLogger(__name__)


async def load_mounted(context: Context) -> None:
    try:
        items = await context.fs.mounts()
    except (JsonRpcError, httpx2.HTTPError) as error:
        logger.warning("vm-herd-fs mounts failed: %r", error)
        return
    src_by_dst = {item["dst"]: item["src"] for item in items if item["type"] == "cattle"}
    async with context.sessionmaker() as session:
        organizations = await session.scalars(select(Organization).where(Organization.type == "cattle"))
        for organization in organizations:
            prefix = context.vm_dir(organization.name, "")
            src = src_by_dst.get(organization.dst)
            if src is None or not src.startswith(prefix):
                continue
            name = src.removeprefix(prefix)
            vm = await session.scalar(select(Vm).where(Vm.organization_id == organization.id, Vm.name == name))
            if vm is not None:
                context.mounted[organization.id] = vm.id
