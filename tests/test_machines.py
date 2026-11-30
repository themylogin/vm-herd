import httpx2
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from tests.conftest import ANSIBLE, FakeVmHerdFs, FakeVmHerdVm, add_organization, add_vms
from vm_herd.context import Context
from vm_herd.machines import load_running
from vm_herd.organizations import LiveConfig
from vm_herd.vm_herd_vm import MachineJson


def context_for(database_path: str, vm: FakeVmHerdVm) -> Context:
    sessionmaker = async_sessionmaker(create_async_engine(f"sqlite+aiosqlite:///{database_path}"))
    return Context(
        sessionmaker,
        "/srv/vm-herd",
        "/tmp/workdir",
        FakeVmHerdFs(),
        vm,
        ANSIBLE,
        "http://192.168.0.3:3082",
        LiveConfig("/nonexistent/config.yaml"),
        "/nonexistent/known_hosts",
    )


def seed(database_path: str) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_organization(database_path, "personal", "Personal", 1, "pet", "Ubuntu-CLI", "/home/themylogin/Dev/%s")
    add_vms(database_path, 1, "a", "b")
    add_vms(database_path, 2, "a")


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("machines", "running"),
    [
        (
            [{"name": "truenas-a", "state": "running"}, {"name": "truenas-b", "state": "poweroff"}],
            {1: True, 2: False, 3: False},
        ),
        ([{"name": "personal-a", "state": "running"}], {1: False, 2: False, 3: True}),
        (
            [{"name": "truenas-a", "state": "saved"}, {"name": "elsewhere", "state": "running"}],
            {1: False, 2: False, 3: False},
        ),
        ([], {1: False, 2: False, 3: False}),
    ],
)
async def test_running_state_from_the_daemon(
    database_path: str, machines: list[MachineJson], running: dict[int, bool]
) -> None:
    seed(database_path)
    vm = FakeVmHerdVm()
    vm.machines = machines

    context = context_for(database_path, vm)
    await load_running(context)

    assert context.running == running


@pytest.mark.anyio
async def test_stopped_vm_loses_its_busy_state(database_path: str) -> None:
    seed(database_path)
    vm = FakeVmHerdVm()
    vm.machines = [{"name": "truenas-a", "state": "poweroff"}]
    context = context_for(database_path, vm)
    context.running[1] = True
    context.busy[1] = True

    await load_running(context)

    assert context.running[1] is False
    assert context.busy == {}


@pytest.mark.anyio
async def test_daemon_down_logs_a_warning_and_marks_nothing(
    database_path: str, caplog: pytest.LogCaptureFixture
) -> None:
    seed(database_path)
    vm = FakeVmHerdVm()
    vm.error = httpx2.ConnectError("Connection refused")

    context = context_for(database_path, vm)
    await load_running(context)

    assert context.running == {}
    assert caplog.messages == ["vm-herd-vm list_vms failed: ConnectError('Connection refused')"]
