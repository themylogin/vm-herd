import logging

import httpx2

from vm_herd.context import Context, apply_states
from vm_herd.jsonrpc import JsonRpcError

logger = logging.getLogger(__name__)


async def load_running(context: Context) -> None:
    try:
        items = await context.vm.list_vms()
    except (JsonRpcError, httpx2.HTTPError) as error:
        logger.warning("vm-herd-vm list_vms failed: %r", error)
        return
    await apply_states(context, items)
