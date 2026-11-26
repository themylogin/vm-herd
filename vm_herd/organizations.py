from collections.abc import Hashable
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session
import yaml

from vm_herd.models import Organization


class UniqueKeyLoader(yaml.SafeLoader):
    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Hashable, Any]:
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise yaml.constructor.ConstructorError(None, None, f"duplicate key {key!r}", key_node.start_mark)
            seen.add(key)
        return super().construct_mapping(node, deep)


class OrganizationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1)
    type: Literal["cattle", "pet"]
    template: str = Field(min_length=1)
    dst: str = Field(min_length=1)

    @field_validator("dst")
    @classmethod
    def dst_is_absolute_path(cls, dst: str) -> str:
        if not dst.startswith("/"):
            raise ValueError("must be an absolute path")
        if "\0" in dst:
            raise ValueError("must not contain a NUL byte")
        return dst

    @model_validator(mode="after")
    def pet_dst_has_placeholder(self) -> Self:
        if self.type == "pet" and "%s" not in self.dst:
            raise ValueError("dst of a pet organization must contain %s")
        return self


class Config(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organizations: dict[str, OrganizationConfig] = Field(min_length=1)


def load_config(path: str) -> Config:
    with open(path) as file:
        return Config.model_validate(yaml.load(file, UniqueKeyLoader))


def sync_organizations(session: Session, config: Config) -> None:
    for order, (name, organization) in enumerate(config.organizations.items()):
        row = session.scalar(select(Organization).where(Organization.name == name))
        if row is None:
            row = Organization(name=name)
            session.add(row)
        row.title = organization.title
        row.order = order
        row.type = organization.type
        row.template = organization.template
        row.dst = organization.dst
    session.commit()
