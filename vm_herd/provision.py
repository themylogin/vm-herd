import asyncio
from asyncio.subprocess import PIPE, STDOUT
import json
import logging
import os
from typing import TypedDict

from pydantic import ValidationError
from sqlalchemy import select, update
import yaml

from vm_herd.context import Context, broadcast, vm_json
from vm_herd.models import Organization, Vm

logger = logging.getLogger(__name__)


class ProvisionOutputJson(TypedDict):
    id: int
    text: str


async def start(context: Context, vm_id: int) -> None:
    async with context.sessionmaker() as session:
        rows = await session.execute(select(Vm, Organization).join(Organization).where(Vm.id == vm_id))
        vm, organization = rows.one()
        vm.provision_state = "running"
        vm.provision_output = ""
        await session.commit()
    await broadcast(context, "vm_updated", vm_json(context, vm))
    context.provisions[vm_id] = asyncio.create_task(run(context, vm, organization))


async def run(context: Context, vm: Vm, organization: Organization) -> None:
    ansible = context.ansible
    hostname = None
    if organization.type == "pet":
        hostname = vm.name
    try:
        try:
            config = await context.config.current()
        except (OSError, ValidationError, yaml.YAMLError) as error:
            await append(context, vm, f"{context.config.path}: {error}\n")
            await finish(context, vm, "failed")
            return
        claude_env: dict[str, str] = {}
        organization_config = config.organizations.get(organization.name)
        if organization_config is not None:
            claude_env = organization_config.claude_env
        variables = {
            "host_ip": ansible.host_ip,
            "workdir_src": context.vm_dir(organization.name, vm.name),
            "workdir": vm.workdir,
            "claude_dir": ansible.claude_dir,
            "ssh_pub_key": ansible.ssh_pub_key,
            "control_codeg_ssh_pub_key": ansible.control_codeg_ssh_pub_key,
            "mounts": json.loads(organization.mounts),
            "claude_extra_env": claude_env,
            "hostname": hostname,
            "timezone": ansible.timezone,
        }
        command = ["ansible-playbook", "-i", f"{vm.ip},", "-u", "root", "--private-key", ansible.ssh_key]
        command += ["-e", json.dumps(variables), ansible.playbook]
        try:
            process = await asyncio.create_subprocess_exec(
                *command, stdout=PIPE, stderr=STDOUT, env=os.environ | {"PYTHONUNBUFFERED": "1"}
            )
        except OSError as error:
            await append(context, vm, f"{error}\n")
            await finish(context, vm, "failed")
            return
        assert process.stdout is not None
        try:
            async for line in process.stdout:
                await append(context, vm, line.decode(errors="replace"))
            code = await process.wait()
        except asyncio.CancelledError:
            process.kill()
            raise
        if code == 0:
            await finish(context, vm, "done")
        else:
            await finish(context, vm, "failed")
    except Exception:
        logger.exception("provision of %s failed", vm.name)
        await finish(context, vm, "failed")
    finally:
        context.provisions.pop(vm.id, None)


async def append(context: Context, vm: Vm, text: str) -> None:
    async with context.sessionmaker() as session:
        await session.execute(update(Vm).where(Vm.id == vm.id).values(provision_output=Vm.provision_output + text))
        await session.commit()
    output: ProvisionOutputJson = {"id": vm.id, "text": text}
    await broadcast(context, "provision_output", output)


async def finish(context: Context, vm: Vm, state: str) -> None:
    async with context.sessionmaker() as session:
        row = await session.get_one(Vm, vm.id)
        row.provision_state = state
        await session.commit()
    await broadcast(context, "vm_updated", vm_json(context, row))


async def fail_interrupted(context: Context) -> None:
    note = Vm.provision_output + "vm-herd stopped during this run\n"
    async with context.sessionmaker() as session:
        interrupted = update(Vm).where(Vm.provision_state == "running")
        await session.execute(interrupted.values(provision_state="failed", provision_output=note))
        await session.commit()
