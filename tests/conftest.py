from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from vm_herd.context import AnsibleConfig
from vm_herd.jsonrpc import JsonRpcError
from vm_herd.models import Organization, Vm
from vm_herd.vm_herd_fs import BindJson, FallbackJson, MountJson, MountType, OverlayJson, VmHerdFs
from vm_herd.vm_herd_vm import DaemonTemplateJson, MachineJson, VmHerdVm

ANSIBLE = AnsibleConfig(
    "tests/ansible/playbook.yml",
    "/ssh/id_rsa",
    "/ssh/id_rsa.pub",
    "192.168.0.3",
    "/home/themylogin/Dev/.claude",
    "/ssh/control-codeg/id_rsa.pub",
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.fixture
def database_path(tmp_path: str, monkeypatch: pytest.MonkeyPatch) -> str:
    path = f"{tmp_path}/vm-herd.db"
    monkeypatch.setenv("DATABASE_PATH", path)
    config = Config()
    config.set_main_option("script_location", "migrations")
    command.upgrade(config, "head")
    return path


def add_organization(
    database_path: str,
    name: str,
    title: str,
    order: int,
    type: str,
    template: str,
    dst: str,
    overlay: str | None = None,
    mounts: str = "[]",
    claude_env: str = "{}",
) -> None:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        organization = Organization(name=name, title=title, order=order, type=type, template=template, dst=dst)
        organization.overlay = overlay
        organization.mounts = mounts
        organization.claude_env = claude_env
        session.add(organization)
        session.commit()


def add_vms(database_path: str, organization_id: int, *ips: str) -> None:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.add_all(
            Vm(
                organization_id=organization_id,
                name=ip,
                ip=ip,
                title=ip,
                template="",
                order=order,
                workdir="/root/work",
                provision_output="",
            )
            for order, ip in enumerate(ips)
        )
        session.commit()


class FakeVmHerdFs(VmHerdFs):
    def __init__(self) -> None:
        self.squash = {"uid": 1000, "gid": 1000}
        self.items: list[MountJson] = []
        self.error: Exception | None = None
        self.umount_error: Exception | None = None
        self.calls: list[tuple[MountType, str, str]] = []
        self.overlays: list[OverlayJson | None] = []
        self.fallbacks: list[FallbackJson | None] = []
        self.umounts: list[str] = []
        self.binds_list: list[BindJson] = []
        self.bind_error: Exception | None = None
        self.unbind_error: Exception | None = None
        self.binds_error: Exception | None = None
        self.bind_calls: list[tuple[str, str]] = []
        self.unbinds: list[str] = []

    async def mount(
        self,
        type: MountType,
        src: str,
        dst: str,
        overlay: OverlayJson | None = None,
        fallback: FallbackJson | None = None,
    ) -> None:
        if self.error is not None:
            raise self.error
        self.calls.append((type, src, dst))
        self.overlays.append(overlay)
        self.fallbacks.append(fallback)

    async def umount(self, dst: str) -> None:
        if self.umount_error is not None:
            raise self.umount_error
        self.umounts.append(dst)

    async def mounts(self) -> list[MountJson]:
        if self.error is not None:
            raise self.error
        return self.items

    async def bind(self, src: str, dst: str) -> None:
        if self.bind_error is not None:
            raise self.bind_error
        self.bind_calls.append((src, dst))

    async def unbind(self, dst: str) -> None:
        if self.unbind_error is not None:
            raise self.unbind_error
        self.unbinds.append(dst)

    async def binds(self) -> list[BindJson]:
        if self.binds_error is not None:
            raise self.binds_error
        return self.binds_list


class FakeVmHerdVm(VmHerdVm):
    def __init__(self) -> None:
        self.templates: list[DaemonTemplateJson] = []
        self.machines: list[MachineJson] = []
        self.error: Exception | None = None
        self.create_error: Exception | None = None
        self.start_error: Exception | None = None
        self.ips: dict[str, str | None] = {}
        self.calls: list[tuple[str, dict[str, object]]] = []

    async def list_templates(self) -> list[DaemonTemplateJson]:
        if self.error is not None:
            raise self.error
        return self.templates

    async def list_vms(self) -> list[MachineJson]:
        if self.error is not None:
            raise self.error
        return self.machines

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
        self.calls.append(
            (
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
        )
        if self.create_error is not None:
            raise self.create_error
        machine: MachineJson = {"name": name, "state": "poweroff"}
        self.machines.append(machine)
        return machine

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
        self.calls.append(
            (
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
        )
        if self.create_error is not None:
            raise self.create_error
        machine: MachineJson = {"name": name, "state": "poweroff"}
        self.machines.append(machine)
        return machine

    async def create_template(self, vm: str, name: str, template: object) -> None:
        self.calls.append(("create_template", {"vm": vm, "name": name, "template": template}))
        if self.error is not None:
            raise self.error

    async def eject_iso(self, name: str) -> None:
        self.calls.append(("eject_iso", {"name": name}))
        if self.error is not None:
            raise self.error

    async def start_vm(self, name: str) -> None:
        self.calls.append(("start_vm", {"name": name}))
        if self.error is not None:
            raise self.error
        if self.start_error is not None:
            raise self.start_error

    async def stop_vm(self, name: str) -> None:
        self.calls.append(("stop_vm", {"name": name}))
        if self.error is not None:
            raise self.error

    async def destroy_vm(self, name: str) -> None:
        self.calls.append(("destroy_vm", {"name": name}))
        if self.error is not None:
            raise self.error
        if not any(machine["name"] == name for machine in self.machines):
            raise JsonRpcError(f"No VM named {name!r}", -32602)
        self.machines = [machine for machine in self.machines if machine["name"] != name]

    async def vm_ip(self, name: str) -> str | None:
        self.calls.append(("vm_ip", {"name": name}))
        if self.error is not None:
            raise self.error
        return self.ips.get(name)
