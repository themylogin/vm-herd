from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from vm_herd.models import Organization, Vm
from vm_herd.vm_herd_fs import MountJson, MountType, VmHerdFs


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


def add_organization(database_path: str, name: str, title: str, order: int, type: str, dst: str) -> None:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.add(Organization(name=name, title=title, order=order, type=type, dst=dst))
        session.commit()


def add_vms(database_path: str, organization_id: int, *ips: str) -> None:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.add_all(Vm(organization_id=organization_id, name=ip, ip=ip, title=ip) for ip in ips)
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
