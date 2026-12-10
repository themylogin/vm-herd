from sqlalchemy import ForeignKey, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Organization(Base):
    __tablename__ = "organization"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(unique=True)
    title: Mapped[str]
    order: Mapped[int]
    type: Mapped[str]
    template: Mapped[str]
    dst: Mapped[str]
    overlay: Mapped[str | None] = mapped_column(Text)
    mounts: Mapped[str] = mapped_column(Text, server_default="[]")
    claude_env: Mapped[str] = mapped_column(Text, server_default="{}")
    active: Mapped[bool] = mapped_column(default=False)


class Vm(Base):
    __tablename__ = "vm"
    __table_args__ = (UniqueConstraint("organization_id", "name", name="uq_vm_organization_id_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organization.id"))
    name: Mapped[str]
    ip: Mapped[str | None]
    title: Mapped[str]
    template: Mapped[str]
    order: Mapped[int]
    workdir: Mapped[str]
    provision_state: Mapped[str | None]
    provision_output: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(default=False)
