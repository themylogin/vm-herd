import asyncio
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
import logging

import httpx2
from sqlalchemy import select

from vm_herd.codeg import TabActivity
from vm_herd.context import Context, ControlJson, broadcast, vm_json
from vm_herd.models import Vm

FetchActivity = Callable[[str], Awaitable[list[TabActivity]]]

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Poll:
    # None: the request timed out on the answer, which says nothing about whether codeg is up or busy.
    busy: bool | None
    reachable: bool | None


async def is_busy(fetch_activity: FetchActivity, ip: str) -> Poll:
    try:
        tabs = await fetch_activity(ip)
    except (httpx2.ConnectError, httpx2.ConnectTimeout, httpx2.HTTPStatusError) as error:
        logger.warning("codeg on %s failed: %r", ip, error)
        return Poll(False, False)
    except httpx2.HTTPError as error:
        logger.warning("codeg on %s failed: %r", ip, error)
        return Poll(None, None)
    return Poll(any(tab.status == "in_progress" or tab.running_background_tasks > 0 for tab in tabs), True)


async def poll_once(context: Context, fetch_activity: FetchActivity) -> None:
    async with context.sessionmaker() as session:
        vms = await session.scalars(select(Vm))
        polled = [(vm, vm.ip) for vm in vms if vm.ip is not None and context.running.get(vm.id, False)]
    control_poll, *results = await asyncio.gather(
        is_busy(fetch_activity, "control-codeg"), *(is_busy(fetch_activity, ip) for _, ip in polled)
    )
    for (vm, _), poll in zip(polled, results):
        if poll.busy is not None and context.busy.get(vm.id, False) != poll.busy:
            context.busy[vm.id] = poll.busy
            await broadcast(context, "vm_updated", vm_json(context, vm))
        if poll.reachable is not None:
            was_reachable = context.reachable.get(vm.id, False)
            context.reachable[vm.id] = poll.reachable
            if poll.reachable and not was_reachable:
                await broadcast(context, "codeg_reachable", {"id": vm.id})
    if control_poll.busy is not None and context.control_busy != control_poll.busy:
        context.control_busy = control_poll.busy
        control: ControlJson = {"busy": control_poll.busy}
        await broadcast(context, "control_updated", control)


async def run(context: Context, fetch_activity: FetchActivity) -> None:
    while True:
        try:
            await poll_once(context, fetch_activity)
        except Exception:
            logger.exception("codeg poll failed")
        await asyncio.sleep(2)
