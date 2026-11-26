from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Vm(Base):
    __tablename__ = "vm"

    id: Mapped[int] = mapped_column(primary_key=True)
    ip: Mapped[str]
    title: Mapped[str]
