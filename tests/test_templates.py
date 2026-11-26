import pytest

from tests.conftest import FakeVmHerdVm
from vm_herd.jsonrpc import JsonRpcError
from vm_herd.models import Organization
from vm_herd.templates import templates_of

TRUENAS_VM = {
    "os_type": "Debian_64",
    "cpus": 4,
    "memory": 6144,
    "disks": 6,
    "disk_size": 16,
    "bridge_adapter": "enp3s0",
    "efi": True,
}


def organization(template: str) -> Organization:
    return Organization(name="truenas", title="TrueNAS", order=0, type="cattle", template=template, dst="/dev/truenas")


@pytest.mark.anyio
async def test_glob_keeps_matching_templates_in_daemon_order() -> None:
    daemon = FakeVmHerdVm()
    daemon.templates = [
        {"name": "TrueNAS-25.04", "template": {"workdir": "/root/work", "vm": TRUENAS_VM | {"cpus": 2}}},
        {"name": "TrueNAS-25.10", "template": {"workdir": "/root/work", "vm": TRUENAS_VM}},
        {"name": "Ubuntu-CLI", "template": {"workdir": "/root/work", "vm": TRUENAS_VM}},
    ]

    templates = await templates_of(daemon, organization("TrueNAS-*"))

    assert list(templates) == ["TrueNAS-25.04", "TrueNAS-25.10"]
    assert templates["TrueNAS-25.04"].vm.cpus == 2
    assert templates["TrueNAS-25.10"].model_dump() == {"workdir": "/root/work", "vm": TRUENAS_VM}


@pytest.mark.anyio
async def test_exact_glob_matches_the_name_only() -> None:
    daemon = FakeVmHerdVm()
    daemon.templates = [
        {"name": "Ubuntu-CLI", "template": {"workdir": "/root/work", "vm": TRUENAS_VM}},
        {"name": "Ubuntu-CLI-old", "template": {"workdir": "/root/work", "vm": TRUENAS_VM}},
    ]

    assert list(await templates_of(daemon, organization("Ubuntu-CLI"))) == ["Ubuntu-CLI"]


@pytest.mark.anyio
async def test_no_match_is_empty() -> None:
    daemon = FakeVmHerdVm()
    daemon.templates = [{"name": "Ubuntu-CLI", "template": {"workdir": "/root/work", "vm": TRUENAS_VM}}]

    assert await templates_of(daemon, organization("TrueNAS-*")) == {}


@pytest.mark.anyio
async def test_incomplete_template_fails_and_names_it() -> None:
    daemon = FakeVmHerdVm()
    vm = {key: value for key, value in TRUENAS_VM.items() if key != "memory"}
    daemon.templates = [{"name": "TrueNAS-25.10", "template": {"workdir": "/root/work", "vm": vm}}]

    with pytest.raises(JsonRpcError, match="^template 'TrueNAS-25.10': vm.memory: Field required$"):
        await templates_of(daemon, organization("TrueNAS-*"))


@pytest.mark.anyio
async def test_template_without_workdir_fails_and_names_it() -> None:
    daemon = FakeVmHerdVm()
    daemon.templates = [{"name": "TrueNAS-25.10", "template": {"vm": TRUENAS_VM}}]

    with pytest.raises(JsonRpcError, match="^template 'TrueNAS-25.10': workdir: Field required$"):
        await templates_of(daemon, organization("TrueNAS-*"))
