import json
from pathlib import Path

from pydantic import ValidationError
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
import yaml

from tests.conftest import add_organization
from vm_herd.models import Organization
from vm_herd.organizations import Config, LiveConfig, load_config, sync_organizations

EXAMPLE = """\
organizations:
  truenas:
    title: TrueNAS
    type: cattle
    template: "TrueNAS-*"
    dst: /home/themylogin/Dev/truenas
  personal:
    title: Personal
    type: pet
    template: Ubuntu-CLI
    dst: /home/themylogin/Dev/%s
"""


def write(tmp_path: Path, text: str) -> str:
    path = tmp_path / "config.yaml"
    path.write_text(text)
    return str(path)


def test_example_file_loads(tmp_path: Path) -> None:
    config = load_config(write(tmp_path, EXAMPLE))

    assert list(config.organizations) == ["truenas", "personal"]
    assert config.organizations["personal"].model_dump() == {
        "title": "Personal",
        "type": "pet",
        "template": "Ubuntu-CLI",
        "dst": "/home/themylogin/Dev/%s",
        "mounts": [],
        "overlay": None,
        "claude_env": {},
    }


OVERLAY = """\
    overlay:
      individual:
        src: /home/themylogin/Dev/.vm-herd/overlay/truenas
        directories: [".idea"]
      shared:
        src: /home/themylogin/Dev/.vm-herd/shared/truenas
      fallback:
        src: /home/themylogin/Dev/.vm-herd/truenas-fallback
"""


def with_overlay(overlay: str) -> str:
    dst = "    dst: /home/themylogin/Dev/truenas\n"
    return EXAMPLE.replace(dst, dst + overlay)


def test_overlay_loads_with_all_members(tmp_path: Path) -> None:
    config = load_config(write(tmp_path, with_overlay(OVERLAY)))

    overlay = config.organizations["truenas"].overlay
    assert overlay is not None
    assert overlay.model_dump() == {
        "individual": {"src": "/home/themylogin/Dev/.vm-herd/overlay/truenas", "directories": [".idea"]},
        "shared": {"src": "/home/themylogin/Dev/.vm-herd/shared/truenas"},
        "fallback": {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"},
    }


def test_overlay_with_only_shared_loads(tmp_path: Path) -> None:
    text = with_overlay("    overlay:\n      shared:\n        src: /home/themylogin/Dev/.vm-herd/shared/truenas\n")

    overlay = load_config(write(tmp_path, text)).organizations["truenas"].overlay

    assert overlay is not None
    assert overlay.model_dump() == {
        "individual": None,
        "shared": {"src": "/home/themylogin/Dev/.vm-herd/shared/truenas"},
        "fallback": None,
    }


def test_overlay_with_only_fallback_loads(tmp_path: Path) -> None:
    text = with_overlay("    overlay:\n      fallback:\n        src: /home/themylogin/Dev/.vm-herd/truenas-fallback\n")

    overlay = load_config(write(tmp_path, text)).organizations["truenas"].overlay

    assert overlay is not None
    assert overlay.model_dump() == {
        "individual": None,
        "shared": None,
        "fallback": {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"},
    }


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (
            EXAMPLE.replace("    dst: /home/themylogin/Dev/%s\n", "    dst: /home/themylogin/Dev/%s\n" + OVERLAY),
            "overlay.individual is only allowed for a cattle organization",
        ),
        (
            EXAMPLE.replace(
                "    dst: /home/themylogin/Dev/%s\n",
                "    dst: /home/themylogin/Dev/%s\n"
                "    overlay:\n      fallback:\n        src: /home/themylogin/Dev/.vm-herd/personal-fallback\n",
            ),
            "overlay.fallback is only allowed for a cattle organization",
        ),
        (with_overlay(OVERLAY.replace("src: /home/themylogin/Dev/.vm-herd/overlay", "src: overlay")), "absolute path"),
        (with_overlay(OVERLAY.replace('directories: [".idea"]', "directories: []")), "directories"),
        (with_overlay(OVERLAY.replace('directories: [".idea"]', 'directories: [".idea/x"]')), "without /"),
        (with_overlay("    overlay:\n      squash:\n        uid: 1000\n"), "squash"),
        (with_overlay("    overlay:\n      fallback:\n        src: truenas-fallback\n"), "absolute path"),
        (
            with_overlay(
                "    overlay:\n      fallback:\n        src: /home/themylogin/Dev/.vm-herd/truenas-fallback\n"
                '        directories: [".git"]\n'
            ),
            "fallback.directories",
        ),
    ],
)
def test_invalid_overlay_is_rejected(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        load_config(write(tmp_path, text))


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("organizations: {}\n", "at least 1 item"),
        (EXAMPLE + "extra: 1\n", "Extra inputs are not permitted"),
        (EXAMPLE.replace("    template: Ubuntu-CLI\n", "    template: Ubuntu-CLI\n    color: red\n"), "color"),
        (EXAMPLE.replace("type: cattle", "type: horse"), "'cattle' or 'pet'"),
        (EXAMPLE.replace("dst: /home/themylogin/Dev/truenas", "dst: Dev/truenas"), "must be an absolute path"),
        (EXAMPLE.replace("dst: /home/themylogin/Dev/truenas", 'dst: "/home/\\0"'), "must not contain a NUL byte"),
        (EXAMPLE.replace("dst: /home/themylogin/Dev/%s", "dst: /home/themylogin/Dev"), "must contain %s"),
        (EXAMPLE.replace("    title: Personal\n", ""), "title"),
    ],
)
def test_invalid_file_is_rejected(tmp_path: Path, text: str, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        load_config(write(tmp_path, text))


def test_mounts_load_for_cattle_and_pet(tmp_path: Path) -> None:
    text = EXAMPLE.replace(
        "    dst: /home/themylogin/Dev/truenas\n",
        "    dst: /home/themylogin/Dev/truenas\n"
        "    mounts:\n"
        "      - src: /home/themylogin/Dev/.vm-herd/truenas/git\n"
        "        dst: /root/.config/git\n"
        "        readonly: true\n",
    ).replace(
        "    dst: /home/themylogin/Dev/%s\n",
        "    dst: /home/themylogin/Dev/%s\n"
        "    mounts:\n"
        "      - src: /home/themylogin/Dev/.vm-herd/personal/git\n"
        "        dst: /root/.config/git\n",
    )

    config = load_config(write(tmp_path, text))

    assert [mount.model_dump() for mount in config.organizations["truenas"].mounts] == [
        {"src": "/home/themylogin/Dev/.vm-herd/truenas/git", "dst": "/root/.config/git", "readonly": True}
    ]
    assert [mount.model_dump() for mount in config.organizations["personal"].mounts] == [
        {"src": "/home/themylogin/Dev/.vm-herd/personal/git", "dst": "/root/.config/git", "readonly": False}
    ]


@pytest.mark.parametrize(
    ("mounts", "message"),
    [
        ("      - src: /home/themylogin/Dev/.vm-herd/truenas/git\n        dst: .config/git\n", "absolute path"),
        ("      - src: git\n        dst: /root/.config/git\n", "absolute path"),
        (
            "      - src: /home/themylogin/Dev/.vm-herd/truenas/git\n        dst: /root/.config/git\n"
            "        owner: root\n",
            "owner",
        ),
        (
            "      - src: /home/themylogin/Dev/.vm-herd/truenas/git\n        dst: /root/.config/git\n"
            "      - src: /home/themylogin/Dev/.vm-herd/truenas/git2\n        dst: /root/.config/git\n",
            "mounts has /root/.config/git more than once",
        ),
    ],
)
def test_invalid_mounts_are_rejected(tmp_path: Path, mounts: str, message: str) -> None:
    text = EXAMPLE.replace(
        "    dst: /home/themylogin/Dev/truenas\n", "    dst: /home/themylogin/Dev/truenas\n    mounts:\n" + mounts
    )

    with pytest.raises(ValidationError, match=message):
        load_config(write(tmp_path, text))


def test_claude_env_loads(tmp_path: Path) -> None:
    text = EXAMPLE.replace(
        "    dst: /home/themylogin/Dev/truenas\n",
        "    dst: /home/themylogin/Dev/truenas\n"
        "    claude_env:\n"
        "      ANTHROPIC_MODEL: claude-opus-5-5\n"
        '      MAX_THINKING_TOKENS: "8000"\n',
    )

    config = load_config(write(tmp_path, text))

    assert config.organizations["truenas"].claude_env == {
        "ANTHROPIC_MODEL": "claude-opus-5-5",
        "MAX_THINKING_TOKENS": "8000",
    }


@pytest.mark.parametrize(
    ("claude_env", "message"),
    [
        ("      MAX_THINKING_TOKENS: 8000\n", "MAX_THINKING_TOKENS"),
        ('      "1FOO": x\n', "'1FOO': must be an environment variable name"),
        ('      "MY-VAR": x\n', "'MY-VAR': must be an environment variable name"),
    ],
)
def test_invalid_claude_env_is_rejected(tmp_path: Path, claude_env: str, message: str) -> None:
    text = EXAMPLE.replace(
        "    dst: /home/themylogin/Dev/truenas\n",
        "    dst: /home/themylogin/Dev/truenas\n    claude_env:\n" + claude_env,
    )

    with pytest.raises(ValidationError, match=message):
        load_config(write(tmp_path, text))


def test_duplicate_organization_name_is_rejected(tmp_path: Path) -> None:
    text = EXAMPLE + "  truenas:\n    title: Again\n    type: cattle\n    template: x\n    dst: /x\n"

    with pytest.raises(yaml.constructor.ConstructorError, match="duplicate key 'truenas'"):
        load_config(write(tmp_path, text))


def test_missing_dst_directory_is_accepted(tmp_path: Path) -> None:
    config = load_config(write(tmp_path, EXAMPLE.replace("/home/themylogin/Dev/%s", "/nonexistent/%s")))

    assert config.organizations["personal"].dst == "/nonexistent/%s"


def organizations(database_path: str) -> list[tuple[int, str, str, int, str, str, str]]:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        rows = session.scalars(select(Organization).order_by(Organization.id))
        return [(row.id, row.name, row.title, row.order, row.type, row.template, row.dst) for row in rows]


def sync(database_path: str, tmp_path: Path, text: str) -> None:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        sync_organizations(session, load_config(write(tmp_path, text)))


def test_sync_inserts_new_organizations_in_file_order(database_path: str, tmp_path: Path) -> None:
    sync(database_path, tmp_path, EXAMPLE)

    assert organizations(database_path) == [
        (1, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas"),
        (2, "personal", "Personal", 1, "pet", "Ubuntu-CLI", "/home/themylogin/Dev/%s"),
    ]


def test_sync_updates_the_title_and_keeps_the_id_and_the_order(database_path: str, tmp_path: Path) -> None:
    sync(database_path, tmp_path, EXAMPLE)

    sync(
        database_path,
        tmp_path,
        """\
organizations:
  personal:
    title: Personal
    type: pet
    template: Ubuntu-CLI
    dst: /home/themylogin/Dev/%s
  truenas:
    title: iX
    type: cattle
    template: "TrueNAS-*"
    dst: /home/themylogin/Dev/truenas
""",
    )

    assert organizations(database_path) == [
        (1, "truenas", "iX", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas"),
        (2, "personal", "Personal", 1, "pet", "Ubuntu-CLI", "/home/themylogin/Dev/%s"),
    ]


def test_sync_appends_a_new_organization_after_a_reorder(database_path: str, tmp_path: Path) -> None:
    add_organization(database_path, "truenas", "TrueNAS", 1, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas")
    add_organization(database_path, "personal", "Personal", 0, "pet", "Ubuntu-CLI", "/home/themylogin/Dev/%s")

    lab = "  lab:\n    title: Lab\n    type: cattle\n    template: Lab\n    dst: /lab\n"
    sync(database_path, tmp_path, EXAMPLE.replace("organizations:\n", "organizations:\n" + lab))

    assert organizations(database_path) == [
        (1, "truenas", "TrueNAS", 1, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas"),
        (2, "personal", "Personal", 0, "pet", "Ubuntu-CLI", "/home/themylogin/Dev/%s"),
        (3, "lab", "Lab", 2, "cattle", "Lab", "/lab"),
    ]


def test_sync_updates_dst(database_path: str, tmp_path: Path) -> None:
    sync(database_path, tmp_path, EXAMPLE)

    sync(database_path, tmp_path, EXAMPLE.replace("dst: /home/themylogin/Dev/truenas", "dst: /home/themylogin/Dev/ix"))

    assert organizations(database_path)[0] == (
        1,
        "truenas",
        "TrueNAS",
        0,
        "cattle",
        "TrueNAS-*",
        "/home/themylogin/Dev/ix",
    )


def test_sync_updates_template(database_path: str, tmp_path: Path) -> None:
    sync(database_path, tmp_path, EXAMPLE)

    sync(database_path, tmp_path, EXAMPLE.replace('template: "TrueNAS-*"', 'template: "TrueNAS-25.*"'))

    assert organizations(database_path)[0] == (
        1,
        "truenas",
        "TrueNAS",
        0,
        "cattle",
        "TrueNAS-25.*",
        "/home/themylogin/Dev/truenas",
    )


def overlays(database_path: str) -> list[str | None]:
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        return list(session.scalars(select(Organization.overlay).order_by(Organization.id)))


def test_sync_stores_the_overlay_and_drops_it_with_the_file(database_path: str, tmp_path: Path) -> None:
    sync(database_path, tmp_path, EXAMPLE)
    assert overlays(database_path) == [None, None]

    sync(database_path, tmp_path, with_overlay(OVERLAY))

    stored = overlays(database_path)
    assert stored[1] is None
    assert stored[0] is not None
    assert json.loads(stored[0]) == {
        "individual": {"src": "/home/themylogin/Dev/.vm-herd/overlay/truenas", "directories": [".idea"]},
        "shared": {"src": "/home/themylogin/Dev/.vm-herd/shared/truenas"},
        "fallback": {"src": "/home/themylogin/Dev/.vm-herd/truenas-fallback"},
    }

    sync(database_path, tmp_path, EXAMPLE)

    assert overlays(database_path) == [None, None]


def test_sync_stores_a_null_fallback_for_an_overlay_without_it(database_path: str, tmp_path: Path) -> None:
    text = with_overlay("    overlay:\n      shared:\n        src: /home/themylogin/Dev/.vm-herd/shared/truenas\n")

    sync(database_path, tmp_path, text)

    stored = overlays(database_path)[0]
    assert stored is not None
    assert json.loads(stored)["fallback"] is None


def test_sync_stores_the_shared_overlay_of_a_pet(database_path: str, tmp_path: Path) -> None:
    text = EXAMPLE.replace(
        "    dst: /home/themylogin/Dev/%s\n",
        "    dst: /home/themylogin/Dev/%s\n"
        "    overlay:\n      shared:\n        src: /home/themylogin/Dev/personal-skills\n",
    )

    sync(database_path, tmp_path, text)

    stored = overlays(database_path)[1]
    assert stored is not None
    assert json.loads(stored) == {
        "individual": None,
        "shared": {"src": "/home/themylogin/Dev/personal-skills"},
        "fallback": None,
    }


def test_sync_stores_the_mounts_and_empties_them_with_the_file(database_path: str, tmp_path: Path) -> None:
    text = EXAMPLE.replace(
        "    dst: /home/themylogin/Dev/truenas\n",
        "    dst: /home/themylogin/Dev/truenas\n"
        "    mounts:\n"
        "      - src: /home/themylogin/Dev/.vm-herd/truenas/git\n"
        "        dst: /root/.config/git\n"
        "        readonly: true\n",
    )

    sync(database_path, tmp_path, text)

    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        stored = list(session.scalars(select(Organization.mounts).order_by(Organization.id)))
    assert stored == [
        '[{"src": "/home/themylogin/Dev/.vm-herd/truenas/git", "dst": "/root/.config/git", "readonly": true}]',
        "[]",
    ]

    sync(database_path, tmp_path, EXAMPLE)

    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        assert list(session.scalars(select(Organization.mounts).order_by(Organization.id))) == ["[]", "[]"]


def test_sync_stores_the_claude_env_and_empties_it_with_the_file(database_path: str, tmp_path: Path) -> None:
    text = EXAMPLE.replace(
        "    dst: /home/themylogin/Dev/truenas\n",
        "    dst: /home/themylogin/Dev/truenas\n"
        "    claude_env:\n"
        "      ANTHROPIC_MODEL: claude-opus-5-5\n"
        '      MAX_THINKING_TOKENS: "8000"\n',
    )

    sync(database_path, tmp_path, text)

    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        stored = list(session.scalars(select(Organization.claude_env).order_by(Organization.id)))
    assert stored == ['{"ANTHROPIC_MODEL": "claude-opus-5-5", "MAX_THINKING_TOKENS": "8000"}', "{}"]

    sync(database_path, tmp_path, EXAMPLE)

    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        assert list(session.scalars(select(Organization.claude_env).order_by(Organization.id))) == ["{}", "{}"]


def test_sync_keeps_organizations_removed_from_the_file(database_path: str, tmp_path: Path) -> None:
    sync(database_path, tmp_path, EXAMPLE)

    sync(database_path, tmp_path, EXAMPLE.split("  personal:")[0])

    assert organizations(database_path) == [
        (1, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas"),
        (2, "personal", "Personal", 1, "pet", "Ubuntu-CLI", "/home/themylogin/Dev/%s"),
    ]


def test_sync_keeps_the_active_flag(database_path: str, tmp_path: Path) -> None:
    sync(database_path, tmp_path, EXAMPLE)
    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        session.get_one(Organization, 2).active = True
        session.commit()

    sync(database_path, tmp_path, EXAMPLE)

    with Session(create_engine(f"sqlite:///{database_path}")) as session:
        assert list(session.scalars(select(Organization.active).order_by(Organization.id))) == [False, True]


def test_file_without_allowed_commands(tmp_path: Path) -> None:
    assert load_config(write(tmp_path, EXAMPLE)).allowed_commands == []


def test_allowed_commands_split_with_quotes(tmp_path: Path) -> None:
    text = EXAMPLE + 'allowed_commands:\n  - gh pr list --repo truenas/*\n  - git log --format "%h %s"\n'

    config = load_config(write(tmp_path, text))

    assert [command.text for command in config.allowed_commands] == [
        "gh pr list --repo truenas/*",
        'git log --format "%h %s"',
    ]
    assert [command.tokens for command in config.allowed_commands] == [
        ["gh", "pr", "list", "--repo", "truenas/*"],
        ["git", "log", "--format", "%h %s"],
    ]


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ('""', "must hold a command"),
        ('gh pr view "1', "No closing quotation"),
        ("1", "must be a string"),
    ],
)
def test_invalid_allowed_command_is_rejected(tmp_path: Path, entry: str, message: str) -> None:
    with pytest.raises(ValidationError, match=f"allowed_commands(.|\\n)*{message}"):
        load_config(write(tmp_path, EXAMPLE + f"allowed_commands:\n  - {entry}\n"))


@pytest.mark.anyio
async def test_allowed_commands_reload_when_the_file_changes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    loads = 0

    def counting_load(path: str) -> Config:
        nonlocal loads
        loads += 1
        return load_config(path)

    monkeypatch.setattr("vm_herd.organizations.load_config", counting_load)
    path = write(tmp_path, EXAMPLE + "allowed_commands:\n  - gh pr list --repo truenas/*\n")
    live = LiveConfig(path)

    first = (await live.current()).allowed_commands
    unchanged = (await live.current()).allowed_commands
    loads_after_unchanged = loads
    write(tmp_path, EXAMPLE + "allowed_commands:\n  - gh pr list --repo iXsystems/*\n  - git status\n")
    changed = (await live.current()).allowed_commands
    write(tmp_path, EXAMPLE + 'allowed_commands:\n  - ""\n')
    with pytest.raises(ValidationError, match="allowed_commands"):
        await live.current()
    assert live.config is not None
    kept = live.config.allowed_commands

    assert [command.text for command in first] == ["gh pr list --repo truenas/*"]
    assert unchanged is first
    assert loads_after_unchanged == 1
    assert [command.text for command in changed] == ["gh pr list --repo iXsystems/*", "git status"]
    assert [command.text for command in kept] == ["gh pr list --repo iXsystems/*", "git status"]


@pytest.mark.anyio
async def test_allowed_commands_missing_file(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        await LiveConfig(f"{tmp_path}/config.yaml").current()


def test_file_without_allowed_repos(tmp_path: Path) -> None:
    assert load_config(write(tmp_path, EXAMPLE)).allowed_repos == []


def test_allowed_repos_load(tmp_path: Path) -> None:
    text = EXAMPLE + "allowed_repos:\n  - git@github.com:truenas/*\n  - https://gitlab.example.com/ix/*\n"

    config = load_config(write(tmp_path, text))

    assert config.allowed_repos == ["git@github.com:truenas/*", "https://gitlab.example.com/ix/*"]


def test_empty_allowed_repo_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValidationError, match="allowed_repos(.|\n)*at least 1 character"):
        load_config(write(tmp_path, EXAMPLE + 'allowed_repos:\n  - ""\n'))
