import asyncio
from collections.abc import Mapping
from dataclasses import dataclass, field
import json
from typing import TypedDict

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from starlette.websockets import WebSocket, WebSocketDisconnect, WebSocketDisconnected

from vm_herd.models import Organization, Vm
from vm_herd.organizations import LiveConfig
from vm_herd.vm_herd_fs import VmHerdFs
from vm_herd.vm_herd_vm import MachineJson, VmHerdVm


class VmJson(TypedDict):
    id: int
    organization_id: int
    name: str
    ip: str | None
    title: str
    template: str
    busy: bool
    mounted: bool
    running: bool
    ip_pending: bool
    provision: str | None


class ControlJson(TypedDict):
    busy: bool


@dataclass(frozen=True)
class AnsibleConfig:
    playbook: str
    ssh_key: str
    ssh_pub_key: str
    host_ip: str
    claude_dir: str
    control_codeg_ssh_pub_key: str
    timezone: str


@dataclass
class Context:
    sessionmaker: async_sessionmaker[AsyncSession]
    data_dir: str
    workdir: str
    fs: VmHerdFs
    vm: VmHerdVm
    ansible: AnsibleConfig
    control_url: str
    config: LiveConfig
    known_hosts: str
    control_busy: bool = False
    states_at: float | None = None
    busy: dict[int, bool] = field(default_factory=dict)
    reachable: dict[int, bool] = field(default_factory=dict)
    mounted: dict[int, int] = field(default_factory=dict)
    running: dict[int, bool] = field(default_factory=dict)
    ip_pending: set[int] = field(default_factory=set)
    provisions: dict[int, asyncio.Task[None]] = field(default_factory=dict)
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
        "template": vm.template,
        "busy": context.busy.get(vm.id, False),
        "mounted": context.mounted.get(vm.organization_id) == vm.id,
        "running": context.running.get(vm.id, False),
        "ip_pending": vm.id in context.ip_pending,
        "provision": vm.provision_state,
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
                context.reachable.pop(vm.id, None)
                context.ip_pending.discard(vm.id)
    return changed


async def broadcast(context: Context, method: str, params: Mapping[str, object]) -> None:
    message = json.dumps({"jsonrpc": "2.0", "method": method, "params": params})
    for socket in list(context.sockets):
        try:
            await socket.send_text(message)
        except (WebSocketDisconnect, WebSocketDisconnected):
            context.sockets.discard(socket)
