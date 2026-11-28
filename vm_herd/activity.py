import asyncio
from collections.abc import Awaitable, Callable
import logging

import httpx2
from sqlalchemy import select

from vm_herd.codeg import ConversationStatus
from vm_herd.context import Context, ControlJson, broadcast, vm_json
from vm_herd.models import Vm

FetchStatuses = Callable[[str], Awaitable[list[ConversationStatus]]]

logger = logging.getLogger(__name__)


async def is_busy(fetch_statuses: FetchStatuses, ip: str) -> bool:
    try:
        statuses = await fetch_statuses(ip)
    except httpx2.HTTPError as error:
        logger.warning("codeg on %s failed: %r", ip, error)
        return False
    return "in_progress" in statuses


async def poll_once(context: Context, fetch_statuses: FetchStatuses) -> None:
    async with context.sessionmaker() as session:
        vms = await session.scalars(select(Vm))
        polled = [(vm, vm.ip) for vm in vms if vm.ip is not None and context.running.get(vm.id, False)]
    control_busy, *results = await asyncio.gather(
        is_busy(fetch_statuses, "control-codeg"), *(is_busy(fetch_statuses, ip) for _, ip in polled)
    )
    for (vm, _), busy in zip(polled, results):
        if context.busy.get(vm.id, False) != busy:
            context.busy[vm.id] = busy
            await broadcast(context, "vm_updated", vm_json(context, vm))
    if context.control_busy != control_busy:
        context.control_busy = control_busy
        control: ControlJson = {"busy": control_busy}
        await broadcast(context, "control_updated", control)


async def run(context: Context, fetch_statuses: FetchStatuses) -> None:
    while True:
        await poll_once(context, fetch_statuses)
        await asyncio.sleep(2)
