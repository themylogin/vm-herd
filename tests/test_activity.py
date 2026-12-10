import asyncio
from collections.abc import Mapping

import httpx2
import pytest
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from tests.conftest import ANSIBLE, FakeVmHerdFs, FakeVmHerdVm, add_organization, add_vms
from vm_herd import activity, api
from vm_herd.codeg import TabActivity
from vm_herd.context import Context
from vm_herd.models import Vm
from vm_herd.organizations import LiveConfig


def context_for(database_path: str, *running: int) -> Context:
    sessionmaker = async_sessionmaker(create_async_engine(f"sqlite+aiosqlite:///{database_path}"))
    context = Context(
        sessionmaker,
        "/srv/vm-herd",
        "/tmp/workdir",
        FakeVmHerdFs(),
        FakeVmHerdVm(),
        ANSIBLE,
        "http://192.168.0.3:3082",
        LiveConfig("/nonexistent/config.yaml"),
        "/nonexistent/known_hosts",
    )
    context.running = dict.fromkeys(running, True)
    return context


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("tabs", "busy"),
    [
        ([TabActivity("in_progress", 0), TabActivity("pending_review", 0)], True),
        ([TabActivity("pending_review", 0), TabActivity("completed", 0), TabActivity("cancelled", 0)], False),
        ([TabActivity("pending_review", 1)], True),
        ([TabActivity("pending_review", 0)], False),
        ([], False),
    ],
)
async def test_busy_rule(database_path: str, tabs: list[TabActivity], busy: bool) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path, 1)

    async def fetch_activity(ip: str) -> list[TabActivity]:
        return tabs

    await activity.poll_once(context, fetch_activity)

    assert context.busy.get(1, False) is busy


@pytest.mark.anyio
async def test_failed_request_is_not_busy_and_logs_a_warning(
    database_path: str, caplog: pytest.LogCaptureFixture
) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path, 1)
    context.busy[1] = True

    async def fetch_activity(ip: str) -> list[TabActivity]:
        raise httpx2.ConnectError("Connection refused")

    await activity.poll_once(context, fetch_activity)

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
    tabs = [TabActivity("pending_review", 0)]

    async def fetch_activity(ip: str) -> list[TabActivity]:
        return tabs

    await activity.poll_once(context, fetch_activity)
    tabs = [TabActivity("in_progress", 0)]
    await activity.poll_once(context, fetch_activity)
    await activity.poll_once(context, fetch_activity)

    assert sent == [
        ("codeg_reachable", {"id": 1}),
        (
            "vm_updated",
            {
                "id": 1,
                "organization_id": 1,
                "name": "192.168.0.254",
                "ip": "192.168.0.254",
                "title": "192.168.0.254",
                "template": "",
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

    async def fetch_activity(ip: str) -> list[TabActivity]:
        polled.append(ip)
        return []

    await activity.poll_once(context, fetch_activity)
    add_vms(database_path, 1, "192.168.0.198")
    context.running[2] = True
    await activity.poll_once(context, fetch_activity)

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
                template="",
                order=1,
                workdir="/root/work",
                provision_output="",
            )
        )
        session.commit()
    context = context_for(database_path, 1)
    polled: list[str] = []

    async def fetch_activity(ip: str) -> list[TabActivity]:
        polled.append(ip)
        return [TabActivity("in_progress", 0)]

    await activity.poll_once(context, fetch_activity)

    assert polled == ["control-codeg", "192.168.0.254"]
    assert context.busy == {1: True}


@pytest.mark.anyio
async def test_stopped_vm_is_not_polled_and_not_busy(database_path: str) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254", "192.168.0.253")
    context = context_for(database_path, 1)
    polled: list[str] = []

    async def fetch_activity(ip: str) -> list[TabActivity]:
        polled.append(ip)
        return [TabActivity("in_progress", 0)]

    await activity.poll_once(context, fetch_activity)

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

    async def fetch_activity(ip: str) -> list[TabActivity]:
        polled.append(ip)
        return [TabActivity("in_progress", 0)]

    await activity.poll_once(context, fetch_activity)
    await activity.poll_once(context, fetch_activity)

    assert polled == ["control-codeg", "control-codeg"]
    assert context.control_busy is True
    assert sent == [("control_updated", {"busy": True})]


@pytest.mark.anyio
async def test_control_codeg_down_is_not_busy_and_vms_are_still_polled(database_path: str) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path, 1)
    context.control_busy = True

    async def fetch_activity(ip: str) -> list[TabActivity]:
        if ip == "control-codeg":
            raise httpx2.ConnectError("Connection refused")
        return [TabActivity("in_progress", 0)]

    await activity.poll_once(context, fetch_activity)

    assert context.control_busy is False
    assert context.busy == {1: True}


@pytest.mark.anyio
async def test_slow_control_codeg_stays_busy(database_path: str) -> None:
    context = context_for(database_path)
    context.control_busy = True

    async def fetch_activity(ip: str) -> list[TabActivity]:
        raise httpx2.ReadTimeout("timed out")

    await activity.poll_once(context, fetch_activity)

    assert context.control_busy is True


@pytest.mark.anyio
@pytest.mark.parametrize(
    "error",
    [
        httpx2.ConnectError("Connection refused"),
        httpx2.ConnectTimeout("timed out"),
        httpx2.HTTPStatusError(
            "401 Unauthorized",
            request=httpx2.Request("POST", "http://192.168.0.254:3080/api/list_opened_tabs"),
            response=httpx2.Response(401),
        ),
    ],
)
async def test_codeg_return_notifies_once(
    database_path: str, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path, 1)
    context.reachable[1] = True
    sent: list[tuple[str, Mapping[str, object]]] = []

    async def record(context: Context, method: str, params: Mapping[str, object]) -> None:
        sent.append((method, params))

    monkeypatch.setattr(activity, "broadcast", record)
    failing = True

    async def fetch_activity(ip: str) -> list[TabActivity]:
        if failing:
            raise error
        return []

    await activity.poll_once(context, fetch_activity)
    assert context.reachable[1] is False
    failing = False
    await activity.poll_once(context, fetch_activity)
    await activity.poll_once(context, fetch_activity)

    assert sent == [("codeg_reachable", {"id": 1})]
    assert context.reachable[1] is True


@pytest.mark.anyio
async def test_slow_answer_keeps_the_codeg_reachable_and_busy(
    database_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path, 1)
    context.reachable[1] = True
    context.busy[1] = True
    sent: list[tuple[str, Mapping[str, object]]] = []

    async def record(context: Context, method: str, params: Mapping[str, object]) -> None:
        sent.append((method, params))

    monkeypatch.setattr(activity, "broadcast", record)
    slow = True

    async def fetch_activity(ip: str) -> list[TabActivity]:
        if slow:
            raise httpx2.ReadTimeout("timed out")
        return []

    await activity.poll_once(context, fetch_activity)
    assert context.reachable[1] is True
    assert context.busy[1] is True
    slow = False
    await activity.poll_once(context, fetch_activity)

    assert [method for method, _ in sent] == ["vm_updated"]


@pytest.mark.anyio
async def test_first_success_of_a_running_vm_notifies(database_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path, 1)
    sent: list[tuple[str, Mapping[str, object]]] = []

    async def record(context: Context, method: str, params: Mapping[str, object]) -> None:
        sent.append((method, params))

    monkeypatch.setattr(activity, "broadcast", record)

    async def fetch_activity(ip: str) -> list[TabActivity]:
        return []

    await activity.poll_once(context, fetch_activity)

    assert sent == [("codeg_reachable", {"id": 1})]


@pytest.mark.anyio
async def test_control_codeg_return_sends_no_codeg_reachable(
    database_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    context = context_for(database_path)
    sent: list[tuple[str, Mapping[str, object]]] = []

    async def record(context: Context, method: str, params: Mapping[str, object]) -> None:
        sent.append((method, params))

    monkeypatch.setattr(activity, "broadcast", record)
    failing = True

    async def fetch_activity(ip: str) -> list[TabActivity]:
        if failing:
            raise httpx2.ConnectError("Connection refused")
        return []

    await activity.poll_once(context, fetch_activity)
    failing = False
    await activity.poll_once(context, fetch_activity)

    assert sent == []


@pytest.mark.anyio
async def test_start_after_a_stop_notifies_again(database_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path, 1)
    context.reachable[1] = True
    sent: list[tuple[str, Mapping[str, object]]] = []

    async def record(context: Context, method: str, params: Mapping[str, object]) -> None:
        sent.append((method, params))

    monkeypatch.setattr(activity, "broadcast", record)
    monkeypatch.setattr(api, "broadcast", record)

    async def fetch_activity(ip: str) -> list[TabActivity]:
        return []

    await api.stop_vm(context, 1)
    assert 1 not in context.reachable
    context.running[1] = True
    await activity.poll_once(context, fetch_activity)

    assert [method for method, _ in sent] == ["vm_updated", "codeg_reachable"]


@pytest.mark.anyio
async def test_run_survives_an_unexpected_error(
    database_path: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    context = context_for(database_path)
    polls = 0
    second_poll = asyncio.Event()

    async def poll_once(context: Context, fetch_activity: activity.FetchActivity) -> None:
        nonlocal polls
        polls += 1
        if polls == 1:
            raise RuntimeError("boom")
        second_poll.set()

    real_sleep = asyncio.sleep
    monkeypatch.setattr(activity, "poll_once", poll_once)
    monkeypatch.setattr(asyncio, "sleep", lambda seconds: real_sleep(0))

    async def fetch_activity(ip: str) -> list[TabActivity]:
        return []

    runner = asyncio.create_task(activity.run(context, fetch_activity))
    await asyncio.wait_for(second_poll.wait(), 5)
    runner.cancel()

    assert caplog.messages == ["codeg poll failed"]
    assert caplog.records[0].exc_info is not None
