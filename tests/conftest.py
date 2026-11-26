from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from vm_herd.context import AnsibleConfig
from vm_herd.models import Organization, Vm
from vm_herd.vm_herd_fs import MountJson, MountType, VmHerdFs
from vm_herd.vm_herd_vm import DaemonTemplateJson, MachineJson, VmHerdVm

ANSIBLE = AnsibleConfig(
    "tests/ansible/playbook.yml", "/ssh/id_rsa", "/ssh/id_rsa.pub", "192.168.0.3", "/home/themylogin/Dev/.claude"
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


def add_organization(database_path: str, name: str, title: str, order: int, type: str, template: str, dst: str) -> None:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.add(Organization(name=name, title=title, order=order, type=type, template=template, dst=dst))
        session.commit()


def add_vms(database_path: str, organization_id: int, *ips: str) -> None:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.add_all(
            Vm(organization_id=organization_id, name=ip, ip=ip, title=ip, workdir="/root/work", provision_output="")
            for ip in ips
        )
        session.commit()


class FakeVmHerdFs(VmHerdFs):
    def __init__(self) -> None:
        self.items: list[MountJson] = []
        self.error: Exception | None = None
        self.calls: list[tuple[MountType, str, str]] = []

    async def mount(self, type: MountType, src: str, dst: str) -> None:
        if self.error is not None:
            raise self.error
        self.calls.append((type, src, dst))

    async def mounts(self) -> list[MountJson]:
        if self.error is not None:
            raise self.error
        return self.items


class FakeVmHerdVm(VmHerdVm):
    def __init__(self) -> None:
        self.templates: list[DaemonTemplateJson] = []
        self.machines: list[MachineJson] = []
        self.error: Exception | None = None
        self.create_error: Exception | None = None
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

    async def start_vm(self, name: str) -> None:
        self.calls.append(("start_vm", {"name": name}))
        if self.error is not None:
            raise self.error

    async def stop_vm(self, name: str) -> None:
        self.calls.append(("stop_vm", {"name": name}))
        if self.error is not None:
            raise self.error

    async def vm_ip(self, name: str) -> str | None:
        self.calls.append(("vm_ip", {"name": name}))
        if self.error is not None:
            raise self.error
        return self.ips.get(name)
