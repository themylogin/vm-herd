import httpx2
import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from tests.conftest import add_organization, add_vms
from vm_herd import activity
from vm_herd.api import Context, VmJson
from vm_herd.codeg import ConversationStatus


def context_for(database_path: str) -> Context:
    return Context(async_sessionmaker(create_async_engine(f"sqlite+aiosqlite:///{database_path}")))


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
    add_organization(database_path, "truenas", "TrueNAS", 0)
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path)

    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        return statuses

    await activity.poll_once(context, fetch_statuses)

    assert context.busy.get(1, False) is busy


@pytest.mark.anyio
async def test_failed_request_is_not_busy_and_logs_a_warning(
    database_path: str, caplog: pytest.LogCaptureFixture
) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0)
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path)
    context.busy[1] = True

    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        raise httpx2.ConnectError("Connection refused")

    await activity.poll_once(context, fetch_statuses)

    assert context.busy[1] is False
    assert caplog.messages == ["codeg on 192.168.0.254 failed: ConnectError('Connection refused')"]


@pytest.mark.anyio
async def test_notifies_only_on_change(database_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0)
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path)
    sent: list[VmJson] = []

    async def record(context: Context, vm: VmJson) -> None:
        sent.append(vm)

    monkeypatch.setattr(activity, "broadcast", record)
    statuses: list[ConversationStatus] = ["pending_review"]

    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        return statuses

    await activity.poll_once(context, fetch_statuses)
    statuses = ["in_progress"]
    await activity.poll_once(context, fetch_statuses)
    await activity.poll_once(context, fetch_statuses)

    assert sent == [{"id": 1, "organization_id": 1, "ip": "192.168.0.254", "title": "192.168.0.254", "busy": True}]


@pytest.mark.anyio
async def test_new_row_is_polled_in_the_next_cycle(database_path: str) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 0)
    add_vms(database_path, 1, "192.168.0.254")
    context = context_for(database_path)
    polled: list[str] = []

    async def fetch_statuses(ip: str) -> list[ConversationStatus]:
        polled.append(ip)
        return []

    await activity.poll_once(context, fetch_statuses)
    add_vms(database_path, 1, "192.168.0.198")
    await activity.poll_once(context, fetch_statuses)

    assert polled == ["192.168.0.254", "192.168.0.254", "192.168.0.198"]
