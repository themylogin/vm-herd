import asyncio
from asyncio.subprocess import PIPE
import hashlib
import os
from pathlib import Path
import socket
import subprocess

import httpx2
import pytest

from tests.conftest import FakeVmHerdVm
from vm_herd.contrib import create_ubuntu_template as command
from vm_herd.templates import VmBlock
from vm_herd.vm_herd_vm import MachineJson

PUBLIC_KEY = "ssh-rsa AAAAB3Nza themylogin@workstation"

AUTOINSTALL = """#cloud-config
version: 1
source:
  id: ubuntu-server-minimal
  search_drivers: false
storage:
  layout:
    name: direct
ssh:
  install-server: true
  allow-pw: false
shutdown: poweroff
user-data:
  hostname: ubuntu
  disable_root: false
  users:
  - name: root
    ssh_authorized_keys:
    - ssh-rsa AAAAB3Nza themylogin@workstation
"""

GRUB = """set timeout=30

loadfont unicode

menuentry "Try or Install Ubuntu Server" {
    set gfxpayload=keep
    linux  /casper/vmlinuz  --- 
    initrd /casper/initrd
}
grub_platform
if [ "$grub_platform" = "efi" ]; then
menuentry 'Boot from next volume' {
    exit 1
}
fi
"""

VM = VmBlock(os_type="Debian_64", cpus=4, memory=6144, disks=1, disk_size=100, bridge_adapter="enp3s0.30", efi=False)
REMASTER = "/home/themylogin/Dev/.vm-herd/vm-herd/cache/ubuntu-26.04.1-live-server-amd64-remaster-v1.iso"


class Clock:
    def __init__(self) -> None:
        self.delays: list[float] = []

    async def sleep(self, seconds: float) -> None:
        self.delays.append(seconds)


def releases(requests: list[httpx2.Request], body: bytes) -> httpx2.MockTransport:
    def handle(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, content=body)

    return httpx2.MockTransport(handle)


def pin_digest(monkeypatch: pytest.MonkeyPatch, body: bytes) -> None:
    monkeypatch.setattr(command, "ISO_SHA256", hashlib.sha256(body).hexdigest())


@pytest.mark.anyio
async def test_ensure_iso_downloads_into_a_new_cache_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pin_digest(monkeypatch, b"ubuntu")
    requests: list[httpx2.Request] = []
    cache = tmp_path / "cache"

    async with httpx2.AsyncClient(transport=releases(requests, b"ubuntu")) as http:
        path = await command.ensure_iso(http, cache)

    assert path == cache / "ubuntu-26.04.1-live-server-amd64.iso"
    assert path.read_bytes() == b"ubuntu"
    assert [str(request.url) for request in requests] == [
        "https://releases.ubuntu.com/26.04/ubuntu-26.04.1-live-server-amd64.iso"
    ]
    assert os.listdir(cache) == ["ubuntu-26.04.1-live-server-amd64.iso"]


@pytest.mark.anyio
async def test_ensure_iso_uses_the_cached_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pin_digest(monkeypatch, b"ubuntu")
    (tmp_path / "ubuntu-26.04.1-live-server-amd64.iso").write_bytes(b"ubuntu")
    requests: list[httpx2.Request] = []

    async with httpx2.AsyncClient(transport=releases(requests, b"other")) as http:
        path = await command.ensure_iso(http, tmp_path)

    assert path == tmp_path / "ubuntu-26.04.1-live-server-amd64.iso"
    assert requests == []


@pytest.mark.anyio
async def test_ensure_iso_removes_a_broken_download(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pin_digest(monkeypatch, b"ubuntu")

    async with httpx2.AsyncClient(transport=releases([], b"ubun")) as http:
        with pytest.raises(SystemExit, match="ubuntu-26.04.1-live-server-amd64.iso"):
            await command.ensure_iso(http, tmp_path)

    assert os.listdir(tmp_path) == []


@pytest.mark.anyio
async def test_ensure_iso_rejects_a_wrong_cached_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    pin_digest(monkeypatch, b"ubuntu")
    (tmp_path / "ubuntu-26.04.1-live-server-amd64.iso").write_bytes(b"other")

    async with httpx2.AsyncClient(transport=releases([], b"ubuntu")) as http:
        with pytest.raises(SystemExit, match="ubuntu-26.04.1-live-server-amd64.iso"):
            await command.ensure_iso(http, tmp_path)


def test_autoinstall_yaml_holds_the_minimal_server_with_the_root_key() -> None:
    assert command.autoinstall_yaml(PUBLIC_KEY) == AUTOINSTALL


def test_grub_cfg_adds_autoinstall_to_the_kernel_line_and_shortens_the_timeout() -> None:
    assert command.grub_cfg(GRUB) == GRUB.replace("set timeout=30", "set timeout=1").replace(
        "    linux  /casper/vmlinuz  --- ", "    linux  /casper/vmlinuz  autoinstall --- "
    )


def source_iso(tmp_path: Path, grub: bool = True) -> Path:
    tree = tmp_path / "tree"
    (tree / "boot" / "grub").mkdir(parents=True)
    if grub:
        (tree / "boot" / "grub" / "grub.cfg").write_text(GRUB)
    source = tmp_path / "source.iso"
    subprocess.run(["xorriso", "-outdev", str(source), "-map", str(tree), "/"], check=True, capture_output=True)
    return source


def extract(iso: Path, member: str, tmp_path: Path) -> str:
    target = tmp_path / "extracted"
    target.unlink(missing_ok=True)
    arguments = ["xorriso", "-indev", str(iso), "-osirrox", "on", "-extract", member, str(target)]
    subprocess.run(arguments, check=True, capture_output=True)
    return target.read_text()


@pytest.mark.anyio
async def test_ensure_remaster_writes_the_autoinstall_and_the_grub_config(tmp_path: Path) -> None:
    source = source_iso(tmp_path)
    cache = tmp_path / "cache"
    cache.mkdir()

    target = await command.ensure_remaster(source, cache, PUBLIC_KEY)

    assert target == cache / "ubuntu-26.04.1-live-server-amd64-remaster-v1.iso"
    assert extract(target, "/autoinstall.yaml", tmp_path) == AUTOINSTALL
    assert extract(target, "/boot/grub/grub.cfg", tmp_path) == command.grub_cfg(GRUB)
    assert os.listdir(cache) == ["ubuntu-26.04.1-live-server-amd64-remaster-v1.iso"]


@pytest.mark.anyio
async def test_ensure_remaster_reuses_the_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "ubuntu-26.04.1-live-server-amd64-remaster-v1.iso").write_bytes(b"remaster")

    async def refuse(*arguments: object, **options: object) -> None:
        raise AssertionError("xorriso ran")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", refuse)

    target = await command.ensure_remaster(tmp_path / "missing.iso", tmp_path, PUBLIC_KEY)

    assert target.read_bytes() == b"remaster"


@pytest.mark.anyio
async def test_ensure_remaster_leaves_nothing_when_xorriso_fails(tmp_path: Path) -> None:
    source = source_iso(tmp_path, grub=False)
    cache = tmp_path / "cache"
    cache.mkdir()

    with pytest.raises(SystemExit, match="grub.cfg"):
        await command.ensure_remaster(source, cache, PUBLIC_KEY)

    assert os.listdir(cache) == []


@pytest.mark.anyio
async def test_build_creates_installs_and_boots_the_machine() -> None:
    daemon = FakeVmHerdVm()
    daemon.machines = [{"name": "template-build-Ubuntu-CLI", "state": "aborted"}]
    clock = Clock()
    states = iter(["aborted", "running", "running", "poweroff"])
    ips = iter([None, None, "192.168.3.7"])

    async def list_vms() -> list[MachineJson]:
        return [{"name": "template-build-Ubuntu-CLI", "state": next(states)}]

    async def vm_ip(name: str) -> str | None:
        daemon.calls.append(("vm_ip", {"name": name}))
        return next(ips)

    daemon.list_vms = list_vms  # type: ignore[method-assign]
    daemon.vm_ip = vm_ip  # type: ignore[method-assign]

    ip = await command.build(daemon, "template-build-Ubuntu-CLI", VM, REMASTER, clock.sleep)

    assert ip == "192.168.3.7"
    assert daemon.calls == [
        ("destroy_vm", {"name": "template-build-Ubuntu-CLI"}),
        (
            "create_vm",
            {
                "name": "template-build-Ubuntu-CLI",
                "template": None,
                "os_type": "Debian_64",
                "cpus": 4,
                "memory": 6144,
                "disks": 1,
                "disk_size": 100,
                "bridge_adapter": "enp3s0.30",
                "efi": False,
                "iso": REMASTER,
            },
        ),
        ("start_vm", {"name": "template-build-Ubuntu-CLI"}),
        ("eject_iso", {"name": "template-build-Ubuntu-CLI"}),
        ("start_vm", {"name": "template-build-Ubuntu-CLI"}),
        ("vm_ip", {"name": "template-build-Ubuntu-CLI"}),
        ("vm_ip", {"name": "template-build-Ubuntu-CLI"}),
        ("vm_ip", {"name": "template-build-Ubuntu-CLI"}),
    ]
    assert clock.delays == [5, 5, 5, 5, 5, 5]


@pytest.mark.anyio
async def test_build_skips_the_destroy_without_a_leftover_machine() -> None:
    daemon = FakeVmHerdVm()
    daemon.ips = {"template-build-Ubuntu-CLI": "192.168.3.7"}

    await command.build(daemon, "template-build-Ubuntu-CLI", VM, REMASTER, Clock().sleep)

    assert [method for method, params in daemon.calls] == ["create_vm", "start_vm", "eject_iso", "start_vm", "vm_ip"]


@pytest.mark.anyio
async def test_build_fails_when_the_install_does_not_end() -> None:
    daemon = FakeVmHerdVm()
    daemon.machines = [{"name": "template-build-Ubuntu-CLI", "state": "running"}]
    clock = Clock()

    async def list_vms() -> list[MachineJson]:
        return [{"name": "template-build-Ubuntu-CLI", "state": "running"}]

    daemon.list_vms = list_vms  # type: ignore[method-assign]

    with pytest.raises(SystemExit, match="^template-build-Ubuntu-CLI did not power off in 3600 seconds$"):
        await command.build(daemon, "template-build-Ubuntu-CLI", VM, REMASTER, clock.sleep)

    assert len(clock.delays) == 720
    assert ("eject_iso", {"name": "template-build-Ubuntu-CLI"}) not in daemon.calls


@pytest.mark.anyio
async def test_wait_for_ssh_retries_every_two_seconds(monkeypatch: pytest.MonkeyPatch) -> None:
    attempts: list[tuple[str, int]] = []
    real_open_connection = asyncio.open_connection

    async def open_connection(host: str, port: int) -> tuple[None, asyncio.StreamWriter]:
        attempts.append((host, port))
        if len(attempts) < 3:
            raise ConnectionRefusedError
        left, right = socket.socketpair()
        right.close()
        return None, (await real_open_connection(sock=left))[1]

    monkeypatch.setattr(asyncio, "open_connection", open_connection)
    clock = Clock()

    await command.wait_for_ssh("192.168.3.7", clock.sleep)

    assert attempts == [("192.168.3.7", 22)] * 3
    assert clock.delays == [2, 2]


@pytest.mark.anyio
async def test_provision_runs_the_playbook_as_root_with_the_key(monkeypatch: pytest.MonkeyPatch) -> None:
    commands: list[tuple[str, ...]] = []
    real_exec = asyncio.create_subprocess_exec

    async def record(*arguments: str, **options: object) -> asyncio.subprocess.Process:
        commands.append(arguments)
        return await real_exec("true", stdout=PIPE)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", record)

    await command.provision("192.168.3.7", "/ssh/id_rsa", PUBLIC_KEY, "/app/contrib/ubuntu/playbook.yml")

    assert commands == [
        (
            "ansible-playbook",
            "-i",
            "192.168.3.7,",
            "-u",
            "root",
            "--private-key",
            "/ssh/id_rsa",
            "-e",
            '{"ssh_public_key": "ssh-rsa AAAAB3Nza themylogin@workstation"}',
            "/app/contrib/ubuntu/playbook.yml",
        )
    ]


@pytest.mark.anyio
async def test_provision_fails_with_the_exit_code(monkeypatch: pytest.MonkeyPatch) -> None:
    real_exec = asyncio.create_subprocess_exec

    async def fail(*arguments: str, **options: object) -> asyncio.subprocess.Process:
        return await real_exec("sh", "-c", "exit 2")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fail)

    with pytest.raises(SystemExit, match="^ansible-playbook exited with code 2$"):
        await command.provision("192.168.3.7", "/ssh/id_rsa", PUBLIC_KEY, "/app/contrib/ubuntu/playbook.yml")


@pytest.mark.anyio
async def test_finish_powers_off_saves_the_template_and_destroys_the_machine(monkeypatch: pytest.MonkeyPatch) -> None:
    commands: list[tuple[str, ...]] = []
    real_exec = asyncio.create_subprocess_exec

    async def record(*arguments: str, **options: object) -> asyncio.subprocess.Process:
        commands.append(arguments)
        return await real_exec("true")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", record)
    daemon = FakeVmHerdVm()
    daemon.machines = [{"name": "template-build-Ubuntu-CLI", "state": "poweroff"}]
    template = {"workdir": "/root/work", "vm": VM.model_dump()}
    clock = Clock()

    await command.finish(
        daemon, "Ubuntu-CLI", "template-build-Ubuntu-CLI", "192.168.3.7", "/ssh/id_rsa", template, clock.sleep
    )

    assert commands == [
        (
            "ssh",
            "-i",
            "/ssh/id_rsa",
            "-o",
            "StrictHostKeyChecking=no",
            "-o",
            "UserKnownHostsFile=/dev/null",
            "root@192.168.3.7",
            "truncate -s 0 /etc/machine-id && systemctl poweroff",
        )
    ]
    assert clock.delays == [5]
    assert daemon.calls == [
        (
            "create_template",
            {
                "vm": "template-build-Ubuntu-CLI",
                "name": "Ubuntu-CLI",
                "template": {
                    "workdir": "/root/work",
                    "vm": {
                        "os_type": "Debian_64",
                        "cpus": 4,
                        "memory": 6144,
                        "disks": 1,
                        "disk_size": 100,
                        "bridge_adapter": "enp3s0.30",
                        "efi": False,
                    },
                },
            },
        ),
        ("destroy_vm", {"name": "template-build-Ubuntu-CLI"}),
    ]


@pytest.mark.anyio
async def test_run_exits_early_when_the_template_exists(tmp_path: Path) -> None:
    contrib = tmp_path / "contrib" / "ubuntu"
    contrib.mkdir(parents=True)
    (contrib / "template.yaml").write_text(
        "workdir: /root/work\nvm: {os_type: Debian_64, cpus: 4, memory: 6144, disks: 1, disk_size: 100, "
        "bridge_adapter: enp3s0.30, efi: false}\n"
    )
    daemon = FakeVmHerdVm()
    daemon.templates = [{"name": "Ubuntu-CLI", "template": {}}]
    cache = tmp_path / "cache"

    async with httpx2.AsyncClient(transport=releases([], b"ubuntu")) as http:
        with pytest.raises(SystemExit, match="^Template 'Ubuntu-CLI' exists$"):
            await command.run(
                "Ubuntu-CLI",
                daemon,
                http,
                "/home/themylogin/Dev/.vm-herd/vm-herd",
                cache,
                tmp_path / "contrib",
                "/ssh/id_rsa",
                PUBLIC_KEY,
                Clock().sleep,
            )

    assert daemon.calls == []
    assert os.listdir(tmp_path) == ["contrib"]
