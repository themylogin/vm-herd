from typing import TypedDict

from vm_herd.jsonrpc import JsonRpcClient


class DaemonTemplateJson(TypedDict):
    name: str
    template: object


class MachineJson(TypedDict):
    name: str
    state: str


class VmHerdVm(JsonRpcClient):
    timeout = 600

    async def list_templates(self) -> list[DaemonTemplateJson]:
        items: list[DaemonTemplateJson] = await self.call("list_templates", {})
        return items

    async def list_vms(self) -> list[MachineJson]:
        items: list[MachineJson] = await self.call("list_vms", {})
        return items

    async def create_vm(
        self,
        name: str,
        template: str,
        os_type: str,
        cpus: int,
        memory: int,
        disks: int,
        disk_size: int,
        bridge_adapter: str,
        efi: bool,
    ) -> MachineJson:
        item: MachineJson = await self.call(
            "create_vm",
            {
                "name": name,
                "template": template,
                "os_type": os_type,
                "cpus": cpus,
                "memory": memory,
                "disks": disks,
                "disk_size": disk_size,
                "bridge_adapter": bridge_adapter,
                "efi": efi,
            },
        )
        return item

    async def create_vm_from_iso(
        self,
        name: str,
        os_type: str,
        cpus: int,
        memory: int,
        disks: int,
        disk_size: int,
        bridge_adapter: str,
        efi: bool,
        iso: str,
    ) -> MachineJson:
        item: MachineJson = await self.call(
            "create_vm",
            {
                "name": name,
                "template": None,
                "os_type": os_type,
                "cpus": cpus,
                "memory": memory,
                "disks": disks,
                "disk_size": disk_size,
                "bridge_adapter": bridge_adapter,
                "efi": efi,
                "iso": iso,
            },
        )
        return item

    async def create_template(self, vm: str, name: str, template: object) -> None:
        await self.call("create_template", {"vm": vm, "name": name, "template": template})

    async def eject_iso(self, name: str) -> None:
        await self.call("eject_iso", {"name": name})

    async def start_vm(self, name: str) -> None:
        await self.call("start_vm", {"name": name})

    async def stop_vm(self, name: str) -> None:
        await self.call("stop_vm", {"name": name})

    async def destroy_vm(self, name: str) -> None:
        await self.call("destroy_vm", {"name": name})

    async def vm_ip(self, name: str) -> str | None:
        ip: str | None = await self.call("vm_ip", {"name": name})
        return ip
