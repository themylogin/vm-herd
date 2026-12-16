import logging
from time import monotonic

import httpx2

from vm_herd.context import Context, apply_states, broadcast, vm_json
from vm_herd.jsonrpc import JsonRpcError

logger = logging.getLogger(__name__)


async def load_running(context: Context) -> None:
    try:
        items = await context.vm.list_vms()
    except (JsonRpcError, httpx2.HTTPError) as error:
        logger.warning("vm-herd-vm list_vms failed: %r", error)
        return
    await apply_states(context, items)
    context.states_at = monotonic()


async def refresh(context: Context) -> None:
    items = await context.vm.list_vms()
    context.states_at = monotonic()
    for vm in await apply_states(context, items):
        await broadcast(context, "vm_updated", vm_json(context, vm))


def states_stale(context: Context) -> bool:
    return context.states_at is None or monotonic() - context.states_at > 300
