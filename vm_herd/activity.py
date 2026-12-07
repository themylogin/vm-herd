import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import logging

import httpx2
from sqlalchemy import select

from vm_herd.codeg import ConversationStatus
from vm_herd.context import Context, ControlJson, broadcast, vm_json
from vm_herd.models import Vm

FetchStatuses = Callable[[str], Awaitable[list[ConversationStatus]]]

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Poll:
    busy: bool
    # None: the request timed out on the answer, which says nothing about whether codeg is up.
    reachable: bool | None


async def is_busy(fetch_statuses: FetchStatuses, ip: str) -> Poll:
    try:
        statuses = await fetch_statuses(ip)
    except (httpx2.ConnectError, httpx2.ConnectTimeout, httpx2.HTTPStatusError) as error:
        logger.warning("codeg on %s failed: %r", ip, error)
        return Poll(False, False)
    except httpx2.HTTPError as error:
        logger.warning("codeg on %s failed: %r", ip, error)
        return Poll(False, None)
    return Poll("in_progress" in statuses, True)


async def poll_once(context: Context, fetch_statuses: FetchStatuses) -> None:
    async with context.sessionmaker() as session:
        vms = await session.scalars(select(Vm))
        polled = [(vm, vm.ip) for vm in vms if vm.ip is not None and context.running.get(vm.id, False)]
    control_poll, *results = await asyncio.gather(
        is_busy(fetch_statuses, "control-codeg"), *(is_busy(fetch_statuses, ip) for _, ip in polled)
    )
    for (vm, _), poll in zip(polled, results):
        if context.busy.get(vm.id, False) != poll.busy:
            context.busy[vm.id] = poll.busy
            await broadcast(context, "vm_updated", vm_json(context, vm))
        if poll.reachable is not None:
            was_reachable = context.reachable.get(vm.id, False)
            context.reachable[vm.id] = poll.reachable
            if poll.reachable and not was_reachable:
                await broadcast(context, "codeg_reachable", {"id": vm.id})
    if context.control_busy != control_poll.busy:
        context.control_busy = control_poll.busy
        control: ControlJson = {"busy": control_poll.busy}
        await broadcast(context, "control_updated", control)


async def run(context: Context, fetch_statuses: FetchStatuses) -> None:
    while True:
        try:
            await poll_once(context, fetch_statuses)
        except Exception:
            logger.exception("codeg poll failed")
        await asyncio.sleep(2)
