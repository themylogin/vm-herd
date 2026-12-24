from collections.abc import Mapping
import os

import anyio
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

from tests.conftest import ANSIBLE, FakeVmHerdFs, FakeVmHerdVm, add_organization
from vm_herd import provision
from vm_herd.context import Context
from vm_herd.models import Vm
from vm_herd.organizations import LiveConfig

DEBUG_LINE = (
    "Provisioning 172.30.0.13: 192.168.0.3:/srv/vm-herd/workdir/truenas/box on /root/work, "
    "192.168.0.3:/home/themylogin/Dev/.claude on /root/.claude, key /ssh/id_rsa.pub, "
    "control key /ssh/control-codeg/id_rsa.pub, hostname None, mounts [], claude_extra_env {}, timezone Europe/Berlin"
)


def context_for(
    database_path: str,
    config: str = "organizations:\n  truenas:\n    title: TrueNAS\n    type: cattle\n    template: x\n    dst: /x\n",
) -> Context:
    config_path = f"{os.path.dirname(database_path)}/config.yaml"
    with open(config_path, "w") as file:
        file.write(config)
    engine = create_async_engine(f"sqlite+aiosqlite:///{database_path}")
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    return Context(
        sessionmaker,
        "/srv/vm-herd",
        "/tmp/workdir",
        FakeVmHerdFs(),
        FakeVmHerdVm(),
        ANSIBLE,
        "http://192.168.0.3:3082",
        LiveConfig(config_path),
        "/nonexistent/known_hosts",
    )


def seed(database_path: str, ip: str, state: str | None = None, output: str = "", mounts: str = "[]") -> None:
    add_organization(
        database_path, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas", mounts=mounts
    )
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        vm = Vm(
            organization_id=1,
            name="box",
            ip=ip,
            title="box",
            template="",
            order=0,
            workdir="/root/work",
            provision_output=output,
        )
        vm.provision_state = state
        session.add(vm)
        session.commit()


def stored(database_path: str) -> tuple[str | None, str]:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        state, output = session.execute(select(Vm.provision_state, Vm.provision_output).where(Vm.id == 1)).one()
        return state, output


def record_broadcasts(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, Mapping[str, object]]]:
    sent: list[tuple[str, Mapping[str, object]]] = []

    async def record(context: Context, method: str, params: Mapping[str, object]) -> None:
        sent.append((method, params))

    monkeypatch.setattr(provision, "broadcast", record)
    return sent


@pytest.mark.anyio
async def test_successful_run_stores_done_and_streams_every_line(
    database_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(database_path, "172.30.0.13")
    context = context_for(database_path)
    sent = record_broadcasts(monkeypatch)

    await provision.start(context, 1)
    assert stored(database_path) == ("running", "")
    assert sent == [("vm_updated", {**sent[0][1], "provision": "running"})]
    await context.provisions[1]

    state, output = stored(database_path)
    assert state == "done"
    assert DEBUG_LINE in output
    assert "PLAY RECAP" in output
    assert sent[-1][0] == "vm_updated"
    assert sent[-1][1]["provision"] == "done"
    lines = [params["text"] for method, params in sent[1:-1] if method == "provision_output"]
    assert len(lines) == len(sent) - 2
    assert "".join(str(line) for line in lines) == output
    assert all(str(line).endswith("\n") for line in lines)
    assert context.provisions == {}


@pytest.mark.anyio
async def test_run_passes_the_mounts_of_the_organization(database_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    mounts = '[{"src": "/home/themylogin/Dev/.vm-herd/truenas/git", "dst": "/root/.config/git", "readonly": true}]'
    seed(database_path, "172.30.0.13", mounts=mounts)
    context = context_for(database_path)
    record_broadcasts(monkeypatch)

    await provision.start(context, 1)
    await context.provisions[1]

    state, output = stored(database_path)
    assert state == "done"
    assert "mounts [192.168.0.3:/home/themylogin/Dev/.vm-herd/truenas/git on /root/.config/git readonly True]" in output


@pytest.mark.anyio
async def test_run_reads_the_claude_env_from_the_file_at_its_start(
    database_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(database_path, "172.30.0.13")
    context = context_for(database_path)
    record_broadcasts(monkeypatch)
    await provision.start(context, 1)
    await context.provisions[1]
    assert stored(database_path)[1].count("claude_extra_env {}") == 1

    await anyio.Path(context.config.path).write_text(
        "organizations:\n  truenas:\n    title: TrueNAS\n    type: cattle\n    template: x\n    dst: /x\n"
        "    claude_env:\n      ANTHROPIC_MODEL: claude-opus-5-5\n"
    )
    await provision.start(context, 1)
    await context.provisions[1]

    state, output = stored(database_path)
    assert state == "done"
    assert 'claude_extra_env {\\"ANTHROPIC_MODEL\\": \\"claude-opus-5-5\\"}' in output


@pytest.mark.anyio
async def test_run_for_an_organization_missing_from_the_file_gets_no_claude_env(
    database_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(database_path, "172.30.0.13")
    context = context_for(
        database_path,
        "organizations:\n  lab:\n    title: Lab\n    type: cattle\n    template: x\n    dst: /x\n"
        "    claude_env:\n      ANTHROPIC_MODEL: claude-opus-5-5\n",
    )
    record_broadcasts(monkeypatch)

    await provision.start(context, 1)
    await context.provisions[1]

    state, output = stored(database_path)
    assert state == "done"
    assert "mounts [], claude_extra_env {}" in output


@pytest.mark.anyio
async def test_invalid_file_fails_the_run_before_the_playbook(
    database_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(database_path, "172.30.0.13")
    context = context_for(
        database_path,
        "organizations:\n  truenas:\n    title: TrueNAS\n    type: cattle\n    template: x\n    dst: /x\n"
        "    claude_env:\n      MAX_THINKING_TOKENS: 8000\n",
    )
    record_broadcasts(monkeypatch)

    await provision.start(context, 1)
    await context.provisions[1]

    state, output = stored(database_path)
    assert state == "failed"
    assert output.startswith(f"{os.path.dirname(database_path)}/config.yaml: 1 validation error for Config\n")
    assert "MAX_THINKING_TOKENS" in output
    assert "PLAY" not in output


@pytest.mark.anyio
async def test_run_passes_the_vm_name_as_hostname_of_a_pet_vm(
    database_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    add_organization(database_path, "personal", "Personal", 0, "pet", "Ubuntu-CLI", "/home/themylogin/Dev/%s")
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.add(
            Vm(
                organization_id=1,
                name="developer",
                ip="172.30.0.13",
                title="developer",
                template="",
                order=0,
                workdir="/root/work",
                provision_output="",
            )
        )
        session.commit()
    context = context_for(database_path)
    record_broadcasts(monkeypatch)

    await provision.start(context, 1)
    await context.provisions[1]

    state, output = stored(database_path)
    assert state == "done"
    assert "hostname developer, mounts []" in output


@pytest.mark.anyio
async def test_failed_playbook_stores_failed_with_the_error(database_path: str) -> None:
    seed(database_path, "172.30.0.99")
    context = context_for(database_path)

    await provision.start(context, 1)
    await context.provisions[1]

    state, output = stored(database_path)
    assert state == "failed"
    assert "fatal: [172.30.0.99]" in output
    assert "boom" in output


@pytest.mark.anyio
async def test_missing_program_stores_failed_with_its_message(
    database_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    seed(database_path, "172.30.0.13")
    context = context_for(database_path)
    monkeypatch.setenv("PATH", "/nowhere")

    await provision.start(context, 1)
    await context.provisions[1]

    state, output = stored(database_path)
    assert state == "failed"
    assert "No such file or directory" in output
    assert "ansible-playbook" in output


@pytest.mark.anyio
async def test_new_run_empties_the_old_output(database_path: str) -> None:
    seed(database_path, "172.30.0.13", "failed", "fatal: old run\n")
    context = context_for(database_path)

    await provision.start(context, 1)
    assert stored(database_path) == ("running", "")
    await context.provisions[1]

    state, output = stored(database_path)
    assert state == "done"
    assert "old run" not in output


@pytest.mark.anyio
async def test_interrupted_run_becomes_failed_with_a_note(database_path: str) -> None:
    seed(database_path, "172.30.0.13", "running", "TASK [Mount the work directory]\n")
    context = context_for(database_path)

    await provision.fail_interrupted(context)

    assert stored(database_path) == ("failed", "TASK [Mount the work directory]\nvm-herd stopped during this run\n")


@pytest.mark.anyio
async def test_finished_run_is_left_alone_on_start(database_path: str) -> None:
    seed(database_path, "172.30.0.13", "done", "PLAY RECAP\n")
    context = context_for(database_path)

    await provision.fail_interrupted(context)

    assert stored(database_path) == ("done", "PLAY RECAP\n")


@pytest.mark.anyio
async def test_unexpected_error_stores_failed_and_logs_it(
    database_path: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    seed(database_path, "172.30.0.13")
    context = context_for(database_path)
    record_broadcasts(monkeypatch)

    async def append(context: Context, vm: Vm, text: str) -> None:
        raise RuntimeError("database is locked")

    monkeypatch.setattr(provision, "append", append)

    await provision.start(context, 1)
    await context.provisions[1]

    assert stored(database_path) == ("failed", "")
    assert context.provisions == {}
    assert caplog.messages == ["provision of box failed"]
    assert "RuntimeError: database is locked" in caplog.text
