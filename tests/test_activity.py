from collections.abc import Mapping

import httpx2
import pytest
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from tests.conftest import ANSIBLE, FakeVmHerdFs, FakeVmHerdVm, add_organization, add_vms
from vm_herd import activity
from vm_herd.codeg import ConversationStatus
from vm_herd.context import Context
from vm_herd.models import Vm


def context_for(database_path: str, *running: int) -> Context:
    sessionmaker = async_sessionmaker(create_async_engine(f"sqlite+aiosqlite:///{database_path}"))
    context = Context(
        sessionmaker, "/srv/vm-herd", "/tmp/workdir", FakeVmHerdFs(), FakeVmHerdVm(), ANSIBLE, "http://192.168.0.3:3082"
    )
    context.running = dict.fromkeys(running, True)
    return context


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("statuses", "busy"),
    [
        (["in_progress", "pending_review"], True),
        (["pending_review", "completed", "cancelled"], False),
        ([], False),
    ],
)
async def test_busy_rule(database_path: str, statuses: list[ConversationStatus], busy: bool) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path, 1)

    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        return statuses

    await activity.poll_once(context, fetch_statuses)

    assert context.busy.get(1, False) is busy


@pytest.mark.anyio
async def test_failed_request_is_not_busy_and_logs_a_warning(
    database_path: str, caplog: pytest.LogCaptureFixture
) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path, 1)
    context.busy[1] = True

    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        raise httpx2.ConnectError("Connection refused")

    await activity.poll_once(context, fetch_statuses)

    assert context.busy[1] is False
    assert caplog.messages == [
        "codeg on control-codeg failed: ConnectError('Connection refused')",
        "codeg on 192.168.0.254 failed: ConnectError('Connection refused')",
    ]


@pytest.mark.anyio
async def test_notifies_only_on_change(database_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path, 1)
    sent: list[tuple[str, Mapping[str, object]]] = []

    async def record(context: Context, method: str, params: Mapping[str, object]) -> None:
        sent.append((method, params))

    monkeypatch.setattr(activity, "broadcast", record)
    statuses: list[ConversationStatus] = ["pending_review"]

    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        return statuses

    await activity.poll_once(context, fetch_statuses)
    statuses = ["in_progress"]
    await activity.poll_once(context, fetch_statuses)
    await activity.poll_once(context, fetch_statuses)

    assert sent == [
        (
            "vm_updated",
            {
                "id": 1,
                "organization_id": 1,
                "name": "192.168.0.254",
                "ip": "192.168.0.254",
                "title": "192.168.0.254",
                "busy": True,
                "mounted": False,
                "running": True,
                "ip_pending": False,
                "provision": None,
            },
        ),
        ("control_updated", {"busy": True}),
    ]


@pytest.mark.anyio
async def test_new_row_is_polled_in_the_next_cycle(database_path: str) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path, 1)
    polled: list[str] = []

    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        polled.append(ip)
        return []

    await activity.poll_once(context, fetch_statuses)
    add_vms(database_path, 1, "192.168.0.198")
    context.running[2] = True
    await activity.poll_once(context, fetch_statuses)

    assert polled == ["control-codeg", "192.168.0.254", "control-codeg", "192.168.0.254", "192.168.0.198"]


@pytest.mark.anyio
async def test_vm_without_ip_is_not_polled_and_not_busy(database_path: str) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.add(
            Vm(
                organization_id=1,
                name="no-ip",
                ip=None,
                title="no-ip",
                order=1,
                workdir="/root/work",
                provision_output="",
            )
        )
        session.commit()
    context = context_for(database_path, 1)
    polled: list[str] = []

    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        polled.append(ip)
        return ["in_progress"]

    await activity.poll_once(context, fetch_statuses)

    assert polled == ["control-codeg", "192.168.0.254"]
    assert context.busy == {1: True}


@pytest.mark.anyio
async def test_stopped_vm_is_not_polled_and_not_busy(database_path: str) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    context = context_for(database_path, 1)
    polled: list[str] = []

    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        polled.append(ip)
        return ["in_progress"]

    await activity.poll_once(context, fetch_statuses)

    assert polled == ["control-codeg", "192.168.0.254"]
    assert context.busy == {1: True}


@pytest.mark.anyio
async def test_control_codeg_is_polled_inside_compose_and_notified_on_change(
    database_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    context = context_for(database_path)
    sent: list[tuple[str, Mapping[str, object]]] = []

    async def record(context: Context, method: str, params: Mapping[str, object]) -> None:
        sent.append((method, params))

    monkeypatch.setattr(activity, "broadcast", record)
    polled: list[str] = []

    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        polled.append(ip)
        return ["in_progress"]

    await activity.poll_once(context, fetch_statuses)
    await activity.poll_once(context, fetch_statuses)

    assert polled == ["control-codeg", "control-codeg"]
    assert context.control_busy is True
    assert sent == [("control_updated", {"busy": True})]


@pytest.mark.anyio
async def test_control_codeg_down_is_not_busy_and_vms_are_still_polled(database_path: str) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path, 1)
    context.control_busy = True

    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        if ip == "control-codeg":
            raise httpx2.ConnectError("Connection refused")
        return ["in_progress"]

    await activity.poll_once(context, fetch_statuses)

    assert context.control_busy is False
    assert context.busy == {1: True}
