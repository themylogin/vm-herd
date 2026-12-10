import asyncio
from collections.abc import Hashable
import json
import os
import re
import shlex
from typing import Annotated, Any, Literal, Self, TypedDict

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session
import yaml

from vm_herd.models import Organization
from vm_herd.vm_herd_fs import FallbackJson, OverlayJson


class UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Hashable, Any]:
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise yaml.constructor.ConstructorError(None, None, f"duplicate key {key!r}", key_node.start_mark)
            seen.add(key)
        return super().construct_mapping(node, deep)


def absolute_path(path: str) -> str:
    if not path.startswith("/"):
        raise ValueError("must be an absolute path")
    if "\0" in path:
        raise ValueError("must not contain a NUL byte")
    return path


def environment_name(name: str) -> str:
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name) is None:
        raise ValueError(f"{name!r}: must be an environment variable name")
    return name


def directory_name(name: str) -> str:
    if not name or "/" in name or "\0" in name:
        raise ValueError("must be a directory name without /")
    return name


class IndividualOverlay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    src: Annotated[str, AfterValidator(absolute_path)]
    directories: list[Annotated[str, AfterValidator(directory_name)]] = Field(min_length=1)


class SharedOverlay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    src: Annotated[str, AfterValidator(absolute_path)]


class FallbackOverlay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    src: Annotated[str, AfterValidator(absolute_path)]


class Overlay(BaseModel):
    model_config = ConfigDict(extra="forbid")

    individual: IndividualOverlay | None = None
    shared: SharedOverlay | None = None
    fallback: FallbackOverlay | None = None


class Mount(BaseModel):
    model_config = ConfigDict(extra="forbid")

    src: Annotated[str, AfterValidator(absolute_path)]
    dst: Annotated[str, AfterValidator(absolute_path)]
    readonly: bool = False


class SharedOverlayJson(TypedDict):
    src: str


class StoredOverlayJson(TypedDict):
    individual: OverlayJson | None
    shared: SharedOverlayJson | None
    fallback: FallbackJson | None


class OrganizationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1)
    type: Literal["cattle", "pet"]
    template: str = Field(min_length=1)
    dst: Annotated[str, AfterValidator(absolute_path)]
    mounts: list[Mount] = []
    overlay: Overlay | None = None
    claude_env: dict[Annotated[str, AfterValidator(environment_name)], str] = {}

    @model_validator(mode="after")
    def pet_dst_has_placeholder(self) -> Self:
        if self.type == "pet" and "%s" not in self.dst:
            raise ValueError("dst of a pet organization must contain %s")
        return self

    @model_validator(mode="after")
    def mount_dst_unique(self) -> Self:
        seen: set[str] = set()
        for mount in self.mounts:
            if mount.dst in seen:
                raise ValueError(f"mounts has {mount.dst} more than once")
            seen.add(mount.dst)
        return self

    @model_validator(mode="after")
    def pet_overlay_only_shared(self) -> Self:
        if self.type == "pet" and self.overlay is not None:
            if self.overlay.individual is not None:
                raise ValueError("overlay.individual is only allowed for a cattle organization")
            if self.overlay.fallback is not None:
                raise ValueError("overlay.fallback is only allowed for a cattle organization")
        return self


class AllowedCommand(BaseModel):
    text: str
    tokens: list[str]

    @classmethod
    def parse(cls, text: object) -> "AllowedCommand":
        if not isinstance(text, str):
            raise ValueError(f"{text!r}: must be a string")
        try:
            tokens = shlex.split(text)
        except ValueError as error:
            raise ValueError(f"{text!r}: {error}") from error
        if not tokens:
            raise ValueError(f"{text!r}: must hold a command")
        return cls(text=text, tokens=tokens)


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organizations: dict[str, OrganizationConfig] = Field(min_length=1)
    allowed_commands: list[Annotated[AllowedCommand, BeforeValidator(AllowedCommand.parse)]] = []
    allowed_repos: list[Annotated[str, Field(min_length=1)]] = []


def load_config(path: str) -> Config:
    with open(path) as file:
        return Config.model_validate(yaml.load(file, UniqueKeyLoader))


class LiveConfig:
    def __init__(self, path: str) -> None:
        self.path = path
        self.config: Config | None = None
        self.signature: tuple[int, int] | None = None

    async def current(self) -> Config:
        stat = await asyncio.to_thread(os.stat, self.path)
        signature = (stat.st_size, stat.st_mtime_ns)
        if signature != self.signature or self.config is None:
            self.config = await asyncio.to_thread(load_config, self.path)
            self.signature = signature
        return self.config


def sync_organizations(session: Session, config: Config) -> None:
    for name, organization in config.organizations.items():
        row = session.scalar(select(Organization).where(Organization.name == name))
        if row is None:
            order = session.scalar(select(func.coalesce(func.max(Organization.order) + 1, 0)))
            row = Organization(name=name, order=order)
            session.add(row)
        row.title = organization.title
        row.type = organization.type
        row.template = organization.template
        row.dst = organization.dst
        row.mounts = json.dumps([mount.model_dump() for mount in organization.mounts])
        row.claude_env = json.dumps(organization.claude_env)
        row.overlay = None
        if organization.overlay is not None:
            row.overlay = json.dumps(organization.overlay.model_dump())
    session.commit()
