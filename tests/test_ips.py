import asyncio

import httpx2
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from tests.conftest import ANSIBLE, FakeVmHerdFs, FakeVmHerdVm, add_organization
from vm_herd import ips, provision
from vm_herd.context import Context, VmJson
from vm_herd.jsonrpc import JsonRpcError
from vm_herd.models import Vm
from vm_herd.organizations import LiveConfig


def context_for(database_path: str, vm: FakeVmHerdVm) -> Context:
    engine = create_async_engine(f"sqlite+aiosqlite:///{database_path}")
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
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


def seed(database_path: str, ip: str | None, provision_state: str | None = None) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        box = Vm(
            organization_id=1,
            name="box",
            ip=ip,
            title="box",
            template="",
            order=0,
            workdir="/root/work",
            provision_output="",
        )
        box.provision_state = provision_state
        session.add(box)
        session.add(
            Vm(
                organization_id=1,
                name="other",
                ip=None,
                title="other",
                template="",
                order=1,
                workdir="/root/work",
                provision_output="",
            )
        )
        session.commit()


def record_starts(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    started: list[int] = []

    async def record(context: Context, vm_id: int) -> None:
        started.append(vm_id)

    monkeypatch.setattr(provision, "start", record)
    return started


def stored_ip(database_path: str) -> str | None:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        return session.scalar(select(Vm.ip).where(Vm.name == "box"))


@pytest.mark.anyio
async def test_address_is_stored_and_broadcast_and_ends_the_resolution(
    database_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(database_path, None)
    vm = FakeVmHerdVm()
    vm.ips = {"truenas-box": "192.168.0.42"}
    context = context_for(database_path, vm)
    context.running[1] = True
    context.ip_pending.add(1)
    sent: list[VmJson] = []

    async def record(context: Context, method: str, item: VmJson) -> None:
        sent.append(item)

    monkeypatch.setattr(ips, "broadcast", record)
    started = record_starts(monkeypatch)

    await ips.resolve_once(context)

    assert stored_ip(database_path) == "192.168.0.42"
    assert started == [1]
    assert context.ip_pending == set()
    assert [(item["id"], item["ip"], item["ip_pending"]) for item in sent] == [(1, "192.168.0.42", False)]
    assert vm.calls == [("vm_ip", {"name": "truenas-box"})]


@pytest.mark.anyio
async def test_no_lease_keeps_the_vm_pending(database_path: str) -> None:
    seed(database_path, None)
    vm = FakeVmHerdVm()
    context = context_for(database_path, vm)
    context.ip_pending.add(1)

    await ips.resolve_once(context)
    await ips.resolve_once(context)

    assert stored_ip(database_path) is None
    assert context.ip_pending == {1}
    assert vm.calls == [("vm_ip", {"name": "truenas-box"}), ("vm_ip", {"name": "truenas-box"})]


@pytest.mark.anyio
async def test_daemon_failure_logs_a_warning_and_keeps_the_vm_pending(
    database_path: str, caplog: pytest.LogCaptureFixture
) -> None:
    seed(database_path, None)
    vm = FakeVmHerdVm()
    vm.error = JsonRpcError("ssh: Connection refused")
    context = context_for(database_path, vm)
    context.ip_pending.add(1)

    await ips.resolve_once(context)

    assert context.ip_pending == {1}
    assert caplog.messages == ["vm-herd-vm vm_ip failed for truenas-box: JsonRpcError('ssh: Connection refused')"]


@pytest.mark.anyio
async def test_connection_failure_is_a_warning_too(database_path: str, caplog: pytest.LogCaptureFixture) -> None:
    seed(database_path, None)
    vm = FakeVmHerdVm()
    vm.error = httpx2.ConnectError("Connection refused")
    context = context_for(database_path, vm)
    context.ip_pending.add(1)

    await ips.resolve_once(context)

    assert context.ip_pending == {1}
    assert caplog.messages == ["vm-herd-vm vm_ip failed for truenas-box: ConnectError('Connection refused')"]


@pytest.mark.anyio
async def test_known_ip_is_replaced_by_the_new_answer(database_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    seed(database_path, "192.168.0.42")
    vm = FakeVmHerdVm()
    vm.ips = {"truenas-box": "192.168.0.43"}
    context = context_for(database_path, vm)
    context.ip_pending.add(1)

    async def record(context: Context, method: str, item: VmJson) -> None:
        pass

    monkeypatch.setattr(ips, "broadcast", record)
    record_starts(monkeypatch)

    await ips.resolve_once(context)

    assert stored_ip(database_path) == "192.168.0.43"


@pytest.mark.anyio
@pytest.mark.parametrize("state", ["done", "failed"])
async def test_provisioned_vm_gets_no_run_when_its_address_arrives(
    database_path: str, monkeypatch: pytest.MonkeyPatch, state: str
) -> None:
    seed(database_path, None, state)
    vm = FakeVmHerdVm()
    vm.ips = {"truenas-box": "192.168.0.42"}
    context = context_for(database_path, vm)
    context.ip_pending.add(1)

    async def record(context: Context, method: str, item: VmJson) -> None:
        pass

    monkeypatch.setattr(ips, "broadcast", record)
    started = record_starts(monkeypatch)

    await ips.resolve_once(context)

    assert stored_ip(database_path) == "192.168.0.42"
    assert started == []


@pytest.mark.anyio
async def test_run_survives_an_unexpected_error(
    database_path: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    context = context_for(database_path, FakeVmHerdVm())
    resolutions = 0
    second_resolution = asyncio.Event()

    async def resolve_once(context: Context) -> None:
        nonlocal resolutions
        resolutions += 1
        if resolutions == 1:
            raise RuntimeError("boom")
        second_resolution.set()

    real_sleep = asyncio.sleep
    monkeypatch.setattr(ips, "resolve_once", resolve_once)
    monkeypatch.setattr(asyncio, "sleep", lambda seconds: real_sleep(0))

    runner = asyncio.create_task(ips.run(context))
    await asyncio.wait_for(second_resolution.wait(), 5)
    runner.cancel()

    assert caplog.messages == ["ip resolution failed"]
    assert caplog.records[0].exc_info is not None
