import asyncio
from asyncio.subprocess import PIPE
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
import os
import posixpath
import re
import shlex
import shutil
import tempfile
import time
from typing import Any, Literal, TypedDict
from urllib.parse import quote

import httpx2
from jsonrpcserver import Result
from jsonrpcserver.result import ErrorResult
from jsonrpcserver.sentinels import NODATA
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from oslash.either import Left
from pydantic import ValidationError
from sqlalchemy import select

from vm_herd import api
from vm_herd.codeg import Codeg, Conversation, ConversationStatus, TabSaveRefused
from vm_herd.context import Context, VmJson
from vm_herd.models import Organization, Vm
from vm_herd.organizations import Config

Model = Literal["opus", "fable", "sonnet", "haiku"]
Effort = Literal["low", "medium", "high", "xhigh", "max"]


class OrganizationItem(TypedDict):
    id: int
    name: str
    title: str
    type: str
    template: str


class Organizations(TypedDict):
    organizations: list[OrganizationItem]


class Templates(TypedDict):
    templates: list[api.TemplateJson]


class VmItem(TypedDict):
    id: int
    organization_id: int
    name: str
    title: str
    ip: str | None
    running: bool
    busy: bool
    provision: str | None


class Vms(TypedDict):
    vms: list[VmItem]


class SessionItem(TypedDict):
    id: int
    title: str
    status: ConversationStatus
    agent_type: str
    created_at: str
    updated_at: str


class Sessions(TypedDict):
    sessions: list[SessionItem]


class CreatedSession(TypedDict):
    id: int


class SessionStatus(TypedDict):
    status: ConversationStatus
    connection: str | None
    message_count: int
    pending_tool_calls: int
    waiting_for_input: bool
    idle: bool
    updated_at: str


class WaitedSessionStatus(SessionStatus):
    timed_out: bool


class Message(TypedDict):
    index: int
    role: str
    blocks: list[dict[str, object]]
    timestamp: str


class MessageAt(TypedDict):
    message: Message | None
    message_count: int


class CommandResult(TypedDict):
    returncode: int
    stdout: str
    stderr: str


class PushResult(TypedDict):
    commit: str
    output: str


async def run_process(
    command: list[str], cwd: str, timeout_seconds: float, env: Mapping[str, str] | None = None
) -> CommandResult:
    process = await asyncio.create_subprocess_exec(*command, cwd=cwd, env=env, stdout=PIPE, stderr=PIPE)
    try:
        stdout, stderr = await asyncio.wait_for(process.communicate(), timeout_seconds)
    except TimeoutError:
        process.kill()
        await process.wait()
        raise
    return {
        "returncode": process.returncode or 0,
        "stdout": stdout.decode(errors="replace"),
        "stderr": stderr.decode(errors="replace"),
    }


def matches_url(mask: str, url: str) -> bool:
    match = re.fullmatch("([^/]*)".join(map(re.escape, mask.split("*"))), url)
    return match is not None and not any(segment.startswith("-") for segment in match.groups())


def matches(tokens: list[str], command: list[str]) -> bool:
    if len(tokens) != len(command):
        return False
    for token, argument in zip(tokens, command):
        if "*" not in token:
            if token != argument:
                return False
        elif argument.startswith("-"):
            return False
        elif re.fullmatch(".*".join(map(re.escape, token.split("*"))), argument, re.DOTALL) is None:
            return False
    return True


def unwrap(result: Result) -> Any:
    # oslash's Either has no public accessor for the value of either side.
    if isinstance(result, Left):
        error: ErrorResult = result._error
        if error.data is NODATA:
            raise ToolError(error.message)
        raise ToolError(str(error.data))
    return result._value.result


def vm_item(vm: VmJson) -> VmItem:
    return {
        "id": vm["id"],
        "organization_id": vm["organization_id"],
        "name": vm["name"],
        "title": vm["title"],
        "ip": vm["ip"],
        "running": vm["running"],
        "busy": vm["busy"],
        "provision": vm["provision"],
    }


@contextmanager
def codeg_errors() -> Iterator[None]:
    try:
        yield
    except httpx2.HTTPStatusError as error:
        raise ToolError(f"codeg on {error.request.url.host}: {error.response.text}") from error
    except httpx2.HTTPError as error:
        raise ToolError(f"codeg: {error!r}") from error
    except TabSaveRefused as error:
        raise ToolError(str(error)) from error


def create_mcp(
    context: Context,
    codeg_for: Callable[[str], Codeg],
    poll_seconds: float = 2,
    timeout_seconds: float = 120,
    push_timeout_seconds: float = 300,
    push_protocols: tuple[str, ...] = ("ssh", "https"),
) -> MCPServer:
    mcp = MCPServer("vm-herd")
    git_env = {
        "PATH": os.environ["PATH"],
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_TERMINAL_PROMPT": "0",
        "HOME": "/nonexistent",
    }

    async def vm_directory(organization: str, vm_name: str, path: str | None, argument: str) -> tuple[str, str]:
        async with context.sessionmaker() as session:
            row = await session.scalar(select(Organization).where(Organization.name == organization))
            if row is None:
                raise ToolError(f"No organization named {organization!r}")
            vm = await session.scalar(select(Vm).where(Vm.organization_id == row.id, Vm.name == vm_name))
            if vm is None:
                raise ToolError(f"No VM named {vm_name!r} in organization {organization!r}")
        if path is None:
            path = vm.workdir
        normalized = posixpath.normpath(path)
        if normalized != vm.workdir and not normalized.startswith(f"{vm.workdir}/"):
            raise ToolError(f"{argument} must be {vm.workdir} or a path inside it")
        directory = f"{context.workdir}/{organization}/{vm_name}"
        relative = normalized[len(vm.workdir) + 1 :]
        if relative:
            directory = f"{directory}/{relative}"
        return path, directory

    async def live_config() -> Config:
        try:
            return await context.config.current()
        except (OSError, ValidationError) as error:
            raise ToolError(f"{context.config.path}: {error}") from error

    async def vm_with_codeg(vm_id: int) -> tuple[Vm, Codeg]:
        async with context.sessionmaker() as session:
            vm = await session.get(Vm, vm_id)
        if vm is None:
            raise ToolError(f"No VM with id {vm_id}")
        if vm.ip is None:
            raise ToolError(f"VM {vm.name!r} has no IP")
        return vm, codeg_for(vm.ip)

    async def conversation(codeg: Codeg, vm: Vm, session_id: int) -> Conversation:
        for item in await codeg.list_conversations():
            if item["id"] == session_id:
                return item
        raise ToolError(f"No session {session_id} on VM {vm.name!r}")

    async def connection_of(codeg: Codeg, vm: Vm, item: Conversation) -> str:
        snapshot = await codeg.snapshot_by_conversation(item["id"])
        if snapshot is not None:
            return snapshot.connection_id
        return await codeg.connect("claude_code", vm.workdir, "bypassPermissions", {}, item["external_id"])

    async def status_of(vm_id: int, session_id: int) -> SessionStatus:
        vm, codeg = await vm_with_codeg(vm_id)
        with codeg_errors():
            item = await conversation(codeg, vm, session_id)
            snapshot = await codeg.snapshot_by_conversation(session_id)
            message_count = await codeg.turn_count(session_id, item["folder_id"])
        connection = None
        pending_tool_calls = 0
        waiting_for_input = False
        if snapshot is not None:
            connection = snapshot.status
            pending_tool_calls = snapshot.pending_tool_calls
            waiting_for_input = snapshot.waiting_for_permission
        return {
            "status": item["status"],
            "connection": connection,
            "message_count": message_count,
            "pending_tool_calls": pending_tool_calls,
            "waiting_for_input": waiting_for_input,
            "idle": item["status"] != "in_progress" and connection != "prompting" and pending_tool_calls == 0,
            "updated_at": item["updated_at"],
        }

    @mcp.tool()
    async def list_organizations() -> Organizations:
        """List the organizations of vm-herd."""
        organizations: list[api.OrganizationJson] = unwrap(await api.list_organizations(context))
        return {
            "organizations": [
                {
                    "id": organization["id"],
                    "name": organization["name"],
                    "title": organization["title"],
                    "type": organization["type"],
                    "template": organization["template"],
                }
                for organization in organizations
            ]
        }

    @mcp.tool()
    async def list_templates(organization_id: int) -> Templates:
        """List the VM templates that an organization can use, with their default sizes."""
        return {"templates": unwrap(await api.list_templates(context, organization_id))}

    @mcp.tool()
    async def list_vms(organization_id: int | None = None) -> Vms:
        """List the VMs with their current state, of one organization when organization_id is given."""
        unwrap(await api.refresh_vms(context))
        vms: list[VmJson] = unwrap(await api.list_vms(context))
        return {
            "vms": [vm_item(vm) for vm in vms if organization_id is None or vm["organization_id"] == organization_id]
        }

    @mcp.tool()
    async def create_vm(
        organization_id: int, name: str, template: str, cpus: int, memory: int, disks: int, disk_size: int
    ) -> VmItem:
        """Create a VM from a template and start it. memory is in MB, disk_size in GB."""
        return vm_item(
            unwrap(await api.create_vm(context, organization_id, name, template, cpus, memory, disks, disk_size))
        )

    @mcp.tool()
    async def list_sessions(vm_id: int) -> Sessions:
        """List the codeg agent sessions in the open tabs of a VM, in tab order."""
        vm, codeg = await vm_with_codeg(vm_id)
        with codeg_errors():
            conversations = await codeg.open_tab_conversations()
        return {
            "sessions": [
                {
                    "id": item["id"],
                    "title": item["title"],
                    "status": item["status"],
                    "agent_type": item["agent_type"],
                    "created_at": item["created_at"],
                    "updated_at": item["updated_at"],
                }
                for item in conversations
            ]
        }

    @mcp.tool()
    async def create_session(
        vm_id: int, prompt: str, model: Model | None = None, effort: Effort | None = None
    ) -> CreatedSession:
        """Start a claude_code agent session in the work directory of a VM, send it the prompt and open its codeg tab.

        Returns at once with the session id; use get_session_status or wait_for_session to follow it.
        """
        vm, codeg = await vm_with_codeg(vm_id)
        config_values: dict[str, str] = {}
        if model is not None:
            config_values["model"] = model
        if effort is not None:
            config_values["effort"] = effort
        with codeg_errors():
            folder_id = await codeg.folder(vm.workdir)
            if folder_id is None:
                raise ToolError(f"codeg on VM {vm.name!r} has no open folder {vm.workdir}")
            connection_id = await codeg.connect("claude_code", vm.workdir, "bypassPermissions", config_values)
            await codeg.prompt(connection_id, prompt, folder_id)
            conversation_id = await codeg.conversation_of(connection_id)
            if conversation_id is None:
                raise ToolError(f"codeg on VM {vm.name!r} created no conversation for connection {connection_id}")
            await codeg.open_tab(folder_id, conversation_id)
        return {"id": conversation_id}

    @mcp.tool()
    async def get_session_status(vm_id: int, session_id: int) -> SessionStatus:
        """Tell whether a session works, waits for input, or is idle.

        idle is true when the agent finished its turn and runs no tool. A background task of the agent can wake
        it again later.
        """
        return await status_of(vm_id, session_id)

    @mcp.tool()
    async def wait_for_session(vm_id: int, session_id: int, timeout_seconds: int = 120) -> WaitedSessionStatus:
        """Wait until a session is idle or waits for input, or until timeout_seconds (at most 300) pass.

        Call it again while timed_out is true.
        """
        if not 1 <= timeout_seconds <= 300:
            raise ToolError("timeout_seconds must be between 1 and 300")
        deadline = time.monotonic() + timeout_seconds
        while True:
            status = await status_of(vm_id, session_id)
            if status["idle"] or status["waiting_for_input"]:
                return WaitedSessionStatus(**status, timed_out=False)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return WaitedSessionStatus(**status, timed_out=True)
            await asyncio.sleep(min(poll_seconds, remaining))

    @mcp.tool()
    async def read_message(vm_id: int, session_id: int, index: int) -> MessageAt:
        """Read the message with this zero-based index of a session.

        message is null when index is at or past message_count.
        """
        vm, codeg = await vm_with_codeg(vm_id)
        with codeg_errors():
            item = await conversation(codeg, vm, session_id)
            turn_at = await codeg.turn(session_id, item["folder_id"], index)
        message: Message | None = None
        if turn_at.turn is not None:
            turn = turn_at.turn
            message = {"index": index, "role": turn["role"], "blocks": turn["blocks"], "timestamp": turn["timestamp"]}
        return {"message": message, "message_count": turn_at.total}

    @mcp.tool()
    async def send_message(vm_id: int, session_id: int, text: str) -> None:
        """Send a further prompt to a session. Returns as soon as codeg accepted it."""
        vm, codeg = await vm_with_codeg(vm_id)
        with codeg_errors():
            item = await conversation(codeg, vm, session_id)
            connection_id = await connection_of(codeg, vm, item)
            await codeg.prompt(connection_id, text, item["folder_id"], session_id)

    @mcp.tool()
    async def set_session_options(
        vm_id: int, session_id: int, model: Model | None = None, effort: Effort | None = None
    ) -> None:
        """Change the model and the effort of a session."""
        if model is None and effort is None:
            raise ToolError("Give model, effort or both")
        vm, codeg = await vm_with_codeg(vm_id)
        with codeg_errors():
            item = await conversation(codeg, vm, session_id)
            connection_id = await connection_of(codeg, vm, item)
            if model is not None:
                await codeg.set_config_option(connection_id, "model", model)
            if effort is not None:
                await codeg.set_config_option(connection_id, "effort", effort)

    @mcp.tool()
    async def run_command(organization: str, vm_name: str, command: list[str], cwd: str | None = None) -> CommandResult:
        """Run one of the allowed commands in the work directory of a VM and return its exit code and output.

        command is a list of arguments, without a shell. cwd is a path inside the VM, at or below its work
        directory; omitted means the work directory. The VM does not need to run.
        """
        if not command:
            raise ToolError("command must hold at least one argument")
        cwd, directory = await vm_directory(organization, vm_name, cwd, "cwd")
        allowed_commands = (await live_config()).allowed_commands
        if not allowed_commands:
            raise ToolError("No command is allowed: config.yaml has no allowed_commands")
        if not any(matches(allowed.tokens, command) for allowed in allowed_commands):
            lines = "\n".join(allowed.text for allowed in allowed_commands)
            raise ToolError(f"Command not allowed. Allowed commands:\n{lines}")
        try:
            return await run_process(command, directory, timeout_seconds)
        except FileNotFoundError as error:
            if error.filename == directory:
                raise ToolError(f"{cwd} does not exist") from error
            raise ToolError(f"{command[0]!r} is not installed") from error
        except TimeoutError as error:
            raise ToolError(f"{shlex.join(command)} did not finish in {timeout_seconds:g} seconds") from error

    @mcp.tool()
    async def push_branch(
        organization: str,
        vm_name: str,
        path: str,
        branch: str,
        remote: str = "origin",
        remote_branch: str | None = None,
        force: bool = False,
    ) -> PushResult:
        """Push a branch of a git repository on a VM to the URL of its remote.

        path is the repository directory inside the VM. The URL of remote must match allowed_repos. The push goes
        through a scratch copy, so hooks and config of the repository never run. remote_branch defaults to branch.
        """
        if remote_branch is None:
            remote_branch = branch
        if not re.fullmatch(r"[A-Za-z0-9._][A-Za-z0-9._-]*", remote):
            raise ToolError(f"{remote!r} is not a remote name")
        for name in (branch, remote_branch):
            if name.startswith("-"):
                raise ToolError(f"{name!r} is not a branch name")
            check = await run_process(["git", "check-ref-format", f"refs/heads/{name}"], "/", push_timeout_seconds)
            if check["returncode"] != 0:
                raise ToolError(f"{name!r} is not a branch name")
        path, directory = await vm_directory(organization, vm_name, path, "path")
        if not await asyncio.to_thread(os.path.isdir, f"{directory}/.git"):
            raise ToolError(f"{path} is not a git repository")
        allowed_repos = (await live_config()).allowed_repos
        if not allowed_repos:
            raise ToolError("No repository is allowed: config.yaml has no allowed_repos")
        config_file = f"{directory}/.git/config"
        read = await run_process(
            ["git", "config", "--file", config_file, "--get", f"remote.{remote}.url"],
            "/",
            push_timeout_seconds,
            git_env,
        )
        if read["returncode"] != 0:
            raise ToolError(f"{path} has no remote {remote!r}")
        url = read["stdout"].strip()
        if not any(matches_url(mask, url) for mask in allowed_repos):
            lines = "\n".join(allowed_repos)
            raise ToolError(f"{url} is not allowed. Allowed repos:\n{lines}")
        deadline = time.monotonic() + push_timeout_seconds
        scratch = await asyncio.to_thread(tempfile.mkdtemp, prefix="vm-herd-push-")

        async def git(*arguments: str, env: Mapping[str, str] = git_env) -> CommandResult:
            return await run_process(["git", *arguments], scratch, max(deadline - time.monotonic(), 0.001), env)

        try:
            await git("init", "-q", "--bare")
            # The file transport clears -c settings for upload-pack, so the ownership exception rides on
            # the upload-pack command line, where only that process sees it.
            fetch = await git(
                "-c",
                "protocol.allow=never",
                "-c",
                "protocol.file.allow=always",
                "fetch",
                "-q",
                "--no-tags",
                "--upload-pack",
                "git -c safe.directory=* upload-pack",
                "--",
                f"file://{quote(directory)}",
                f"refs/heads/{branch}",
            )
            if fetch["returncode"] != 0:
                raise ToolError(f"fetch of {branch!r} from {path} failed: {fetch['stderr']}")
            commit = (await git("rev-parse", "FETCH_HEAD"))["stdout"].strip()
            arguments = ["-c", "protocol.allow=never"]
            for protocol in push_protocols:
                arguments += ["-c", f"protocol.{protocol}.allow=always"]
            arguments.append("push")
            if force:
                arguments.append("--force")
            arguments += ["--", url, f"FETCH_HEAD:refs/heads/{remote_branch}"]
            ssh = shlex.join(
                [
                    "ssh",
                    "-i",
                    context.ansible.ssh_key,
                    "-o",
                    "IdentitiesOnly=yes",
                    "-o",
                    "BatchMode=yes",
                    "-o",
                    "StrictHostKeyChecking=accept-new",
                    "-o",
                    f"UserKnownHostsFile={context.known_hosts}",
                ]
            )
            push = await git(*arguments, env=git_env | {"GIT_SSH_COMMAND": ssh})
            if push["returncode"] != 0:
                raise ToolError(f"push to {url} failed: {push['stderr']}")
            return {"commit": commit, "output": push["stderr"]}
        except TimeoutError as error:
            raise ToolError(f"push of {branch!r} did not finish in {push_timeout_seconds:g} seconds") from error
        finally:
            await asyncio.to_thread(shutil.rmtree, scratch, ignore_errors=True)

    return mcp
