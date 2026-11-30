import httpx2
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from tests.conftest import ANSIBLE, FakeVmHerdFs, FakeVmHerdVm, add_organization, add_vms
from vm_herd.context import Context
from vm_herd.mounts import load_mounted
from vm_herd.organizations import LiveConfig
from vm_herd.vm_herd_fs import MountJson

TRUENAS_DST = "/home/themylogin/Dev/truenas"


def context_for(database_path: str, fs: FakeVmHerdFs) -> Context:
    sessionmaker = async_sessionmaker(create_async_engine(f"sqlite+aiosqlite:///{database_path}"))
    return Context(
        sessionmaker,
        "/srv/vm-herd",
        "/tmp/workdir",
        fs,
        FakeVmHerdVm(),
        ANSIBLE,
        "http://192.168.0.3:3082",
        LiveConfig("/nonexistent/config.yaml"),
        "/nonexistent/known_hosts",
    )


def seed(database_path: str) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_organization(database_path, "personal", "Personal", 1, "pet", "Ubuntu-CLI", "/home/themylogin/Dev/%s")
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    add_vms(database_path, 2, "workstation")


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("items", "mounted"),
    [
        (
            [{"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/192.168.0.253", "dst": TRUENAS_DST}],
            {1: 2},
        ),
        ([{"type": "cattle", "src": None, "dst": TRUENAS_DST}], {}),
        ([{"type": "cattle", "src": "/elsewhere/192.168.0.253", "dst": TRUENAS_DST}], {}),
        ([{"type": "cattle", "src": "/srv/vm-herd/workdir/truenas/gone", "dst": TRUENAS_DST}], {}),
        (
            [
                {
                    "type": "pet",
                    "src": "/srv/vm-herd/workdir/personal/workstation",
                    "dst": "/home/themylogin/Dev/workstation",
                }
            ],
            {},
        ),
    ],
)
async def test_initial_mounted_state(database_path: str, items: list[MountJson], mounted: dict[int, int]) -> None:
    seed(database_path)
    fs = FakeVmHerdFs()
    fs.items = items

    context = context_for(database_path, fs)
    await load_mounted(context)

    assert context.mounted == mounted


@pytest.mark.anyio
async def test_daemon_down_logs_a_warning_and_marks_nothing(
    database_path: str, caplog: pytest.LogCaptureFixture
) -> None:
    seed(database_path)
    fs = FakeVmHerdFs()
    fs.error = httpx2.ConnectError("Connection refused")

    context = context_for(database_path, fs)
    await load_mounted(context)

    assert context.mounted == {}
    assert caplog.messages == ["vm-herd-fs mounts failed: ConnectError('Connection refused')"]
