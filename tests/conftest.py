from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from vm_herd.models import Organization, Vm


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


def add_organization(database_path: str, name: str, title: str, order: int) -> None:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.add(Organization(name=name, title=title, order=order))
        session.commit()


def add_vms(database_path: str, organization_id: int, *ips: str) -> None:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.add_all(Vm(organization_id=organization_id, ip=ip, title=ip) for ip in ips)
        session.commit()
