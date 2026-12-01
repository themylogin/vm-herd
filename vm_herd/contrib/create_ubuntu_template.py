import argparse
import asyncio
from asyncio.subprocess import PIPE, STDOUT
from collections.abc import Awaitable, Callable
import hashlib
import json
import os
from pathlib import Path
import tempfile

import httpx2
import yaml

from vm_herd.jsonrpc import JsonRpcError
from vm_herd.templates import Template, VmBlock
from vm_herd.vm_herd_vm import VmHerdVm

ISO_NAME = "ubuntu-26.04.1-live-server-amd64.iso"
ISO_SHA256 = "cc8a95cde20f6ced61a322420de00f10cc3c90ced545daa46cb9c1a117f1d927"
REMASTER_NAME = "ubuntu-26.04.1-live-server-amd64-remaster-v1.iso"

Sleep = Callable[[float], Awaitable[None]]


def sha256_of(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


async def ensure_iso(http: httpx2.AsyncClient, cache: Path) -> Path:
    path = cache / ISO_NAME
    if await asyncio.to_thread(path.exists):
        if await asyncio.to_thread(sha256_of, path) != ISO_SHA256:
            raise SystemExit(f"{path} has a wrong SHA-256; remove it")
        return path
    await asyncio.to_thread(cache.mkdir, parents=True, exist_ok=True)
    part = cache / f"{ISO_NAME}.part"
    print(f"Downloading https://releases.ubuntu.com/26.04/{ISO_NAME}")
    async with http.stream("GET", f"https://releases.ubuntu.com/26.04/{ISO_NAME}") as response:
        response.raise_for_status()
        with part.open("wb") as file:
            async for chunk in response.aiter_bytes():
                file.write(chunk)
    if await asyncio.to_thread(sha256_of, part) != ISO_SHA256:
        part.unlink()
        raise SystemExit(f"The download of {ISO_NAME} has a wrong SHA-256")
    part.rename(path)
    return path


def autoinstall_yaml(public_key: str) -> str:
    config = {
        "version": 1,
        "source": {"id": "ubuntu-server-minimal", "search_drivers": False},
        "storage": {"layout": {"name": "direct"}},
        "ssh": {"install-server": True, "allow-pw": False},
        "shutdown": "poweroff",
        "user-data": {
            "hostname": "ubuntu",
            "disable_root": False,
            "users": [{"name": "root", "ssh_authorized_keys": [public_key]}],
        },
    }
    return "#cloud-config\n" + yaml.safe_dump(config, sort_keys=False)


def grub_cfg(original: str) -> str:
    lines = []
    for line in original.splitlines(keepends=True):
        if line.lstrip().startswith("linux") and " ---" in line:
            line = line.replace(" ---", " autoinstall ---", 1)
        elif line.startswith("set timeout="):
            line = "set timeout=1\n"
        lines.append(line)
    return "".join(lines)


async def xorriso(*arguments: str) -> None:
    process = await asyncio.create_subprocess_exec("xorriso", *arguments, stdout=PIPE, stderr=STDOUT)
    output, _ = await process.communicate()
    if process.returncode != 0:
        raise SystemExit(output.decode(errors="replace"))


async def ensure_remaster(source: Path, cache: Path, public_key: str) -> Path:
    target = cache / REMASTER_NAME
    if await asyncio.to_thread(target.exists):
        return target
    print(f"Writing {target}")
    partial = cache / f"{REMASTER_NAME}.tmp"
    with tempfile.TemporaryDirectory() as directory:
        original = Path(directory, "original.cfg")
        await xorriso("-indev", str(source), "-osirrox", "on", "-extract", "/boot/grub/grub.cfg", str(original))
        grub = Path(directory, "grub.cfg")
        autoinstall = Path(directory, "autoinstall.yaml")
        await asyncio.to_thread(grub.write_text, grub_cfg(await asyncio.to_thread(original.read_text)))
        await asyncio.to_thread(autoinstall.write_text, autoinstall_yaml(public_key))
        try:
            await xorriso(
                *["-indev", str(source), "-outdev", str(partial), "-boot_image", "any", "replay"],
                *["-map", str(autoinstall), "/autoinstall.yaml", "-map", str(grub), "/boot/grub/grub.cfg"],
            )
        except SystemExit:
            partial.unlink(missing_ok=True)
            raise
    partial.rename(target)
    return target


async def wait_for_poweroff(daemon: VmHerdVm, machine_name: str, attempts: int, sleep: Sleep) -> None:
    for _ in range(attempts):
        await sleep(5)
        states = {machine["name"]: machine["state"] for machine in await daemon.list_vms()}
        if states.get(machine_name) == "poweroff":
            return
    raise SystemExit(f"{machine_name} did not power off in {attempts * 5} seconds")


async def build(daemon: VmHerdVm, machine_name: str, vm: VmBlock, iso: str, sleep: Sleep) -> str:
    if any(machine["name"] == machine_name for machine in await daemon.list_vms()):
        print(f"Destroying the leftover machine {machine_name}")
        await daemon.destroy_vm(machine_name)
    print(f"Creating {machine_name}")
    await daemon.create_vm_from_iso(
        machine_name, vm.os_type, vm.cpus, vm.memory, vm.disks, vm.disk_size, vm.bridge_adapter, vm.efi, iso
    )
    print("Installing")
    await daemon.start_vm(machine_name)
    await wait_for_poweroff(daemon, machine_name, 720, sleep)
    print("Booting the installed system")
    await daemon.eject_iso(machine_name)
    await daemon.start_vm(machine_name)
    for _ in range(120):
        await sleep(5)
        ip = await daemon.vm_ip(machine_name)
        if ip is not None:
            print(f"IP {ip}")
            return ip
    raise SystemExit(f"{machine_name} got no IP in 600 seconds")


async def wait_for_ssh(ip: str, sleep: Sleep) -> None:
    for _ in range(150):
        try:
            _, writer = await asyncio.open_connection(ip, 22)
        except OSError:
            await sleep(2)
            continue
        writer.close()
        await writer.wait_closed()
        return
    raise SystemExit(f"{ip} did not accept SSH in 300 seconds")


async def provision(ip: str, ssh_key: str, public_key: str, playbook: str) -> None:
    print("Provisioning")
    variables = json.dumps({"ssh_public_key": public_key})
    command = ["ansible-playbook", "-i", f"{ip},", "-u", "root", "--private-key", ssh_key, "-e", variables, playbook]
    process = await asyncio.create_subprocess_exec(*command, env=os.environ | {"PYTHONUNBUFFERED": "1"})
    code = await process.wait()
    if code != 0:
        raise SystemExit(f"ansible-playbook exited with code {code}")


async def finish(
    daemon: VmHerdVm, name: str, machine_name: str, ip: str, ssh_key: str, template: object, sleep: Sleep
) -> None:
    print("Powering off")
    command = ["ssh", "-i", ssh_key, "-o", "StrictHostKeyChecking=no", "-o", "UserKnownHostsFile=/dev/null"]
    command += [f"root@{ip}", "truncate -s 0 /etc/machine-id && systemctl poweroff"]
    process = await asyncio.create_subprocess_exec(*command)
    await process.wait()
    await wait_for_poweroff(daemon, machine_name, 60, sleep)
    print(f"Saving the template {name}")
    await daemon.create_template(machine_name, name, template)
    await daemon.destroy_vm(machine_name)


async def run(
    name: str,
    daemon: VmHerdVm,
    http: httpx2.AsyncClient,
    data_dir: str,
    cache: Path,
    contrib: Path,
    ssh_key: str,
    public_key: str,
    sleep: Sleep,
) -> None:
    content = yaml.safe_load((contrib / "ubuntu" / "template.yaml").read_text())
    template = Template.model_validate(content)
    if any(item["name"] == name for item in await daemon.list_templates()):
        raise SystemExit(f"Template {name!r} exists")
    source = await ensure_iso(http, cache)
    remaster = await ensure_remaster(source, cache, public_key)
    machine_name = f"template-build-{name}"
    ip = await build(daemon, machine_name, template.vm, f"{data_dir}/cache/{remaster.name}", sleep)
    await wait_for_ssh(ip, sleep)
    await provision(ip, ssh_key, public_key, str(contrib / "ubuntu" / "playbook.yml"))
    await finish(daemon, name, machine_name, ip, ssh_key, content, sleep)
    print("Done")


async def main(name: str, public_key: str) -> None:
    async with httpx2.AsyncClient() as http:
        try:
            await run(
                name,
                VmHerdVm(os.environ["VM_HERD_VM_URL"], http),
                http,
                os.environ["DATA_DIR"],
                Path(os.environ["CACHE_PATH"]),
                Path(os.environ["CONTRIB_PATH"]),
                os.environ["SSH_KEY_PATH"],
                public_key,
                asyncio.sleep,
            )
        except JsonRpcError as error:
            raise SystemExit(str(error)) from error


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Build a vm-herd-vm template from the Ubuntu server ISO")
    parser.add_argument("name", help="the template name, for example Ubuntu-CLI")
    asyncio.run(main(parser.parse_args().name, Path(os.environ["SSH_PUB_KEY_PATH"]).read_text().strip()))
