import json
from pathlib import Path

from pydantic import ValidationError
import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
import yaml

from tests.conftest import add_organization
from vm_herd.models import Organization
from vm_herd.organizations import load_config, sync_organizations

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
        "overlay": None,
    }


OVERLAY = """\
    overlay:
      individual:
        src: /home/themylogin/Dev/.vm-herd/overlay/truenas
        directories: [".idea"]
      shared:
        src: /home/themylogin/Dev/.vm-herd/shared/truenas
"""


def with_overlay(overlay: str) -> str:
    dst = "    dst: /home/themylogin/Dev/truenas\n"
    return EXAMPLE.replace(dst, dst + overlay)


def test_overlay_loads_with_both_members(tmp_path: Path) -> None:
    config = load_config(write(tmp_path, with_overlay(OVERLAY)))

    overlay = config.organizations["truenas"].overlay
    assert overlay is not None
    assert overlay.model_dump() == {
        "individual": {"src": "/home/themylogin/Dev/.vm-herd/overlay/truenas", "directories": [".idea"]},
        "shared": {"src": "/home/themylogin/Dev/.vm-herd/shared/truenas"},
    }


def test_overlay_with_only_shared_loads(tmp_path: Path) -> None:
    text = with_overlay("    overlay:\n      shared:\n        src: /home/themylogin/Dev/.vm-herd/shared/truenas\n")

    overlay = load_config(write(tmp_path, text)).organizations["truenas"].overlay

    assert overlay is not None
    assert overlay.model_dump() == {
        "individual": None,
        "shared": {"src": "/home/themylogin/Dev/.vm-herd/shared/truenas"},
    }


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (
            EXAMPLE.replace("    dst: /home/themylogin/Dev/%s\n", "    dst: /home/themylogin/Dev/%s\n" + OVERLAY),
            "overlay is only allowed for a cattle organization",
        ),
        (with_overlay(OVERLAY.replace("src: /home/themylogin/Dev/.vm-herd/overlay", "src: overlay")), "absolute path"),
        (with_overlay(OVERLAY.replace('directories: [".idea"]', "directories: []")), "directories"),
        (with_overlay(OVERLAY.replace('directories: [".idea"]', 'directories: [".idea/x"]')), "without /"),
        (with_overlay("    overlay:\n      squash:\n        uid: 1000\n"), "squash"),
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
    }

    sync(database_path, tmp_path, EXAMPLE)

    assert overlays(database_path) == [None, None]


def test_sync_keeps_organizations_removed_from_the_file(database_path: str, tmp_path: Path) -> None:
    sync(database_path, tmp_path, EXAMPLE)

    sync(database_path, tmp_path, EXAMPLE.split("  personal:")[0])

    assert organizations(database_path) == [
        (1, "truenas", "TrueNAS", 0, "cattle", "TrueNAS-*", "/home/themylogin/Dev/truenas"),
        (2, "personal", "Personal", 1, "pet", "Ubuntu-CLI", "/home/themylogin/Dev/%s"),
    ]
