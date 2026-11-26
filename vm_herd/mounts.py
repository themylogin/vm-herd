import logging

import httpx2
from sqlalchemy import select

from vm_herd.api import Context
from vm_herd.models import Organization, Vm
from vm_herd.vm_herd_fs import VmHerdFsError

logger = logging.getLogger(__name__)


async def load_mounted(context: Context) -> None:
    try:
        items = await context.fs.mounts()
    except (VmHerdFsError, httpx2.HTTPError) as error:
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
