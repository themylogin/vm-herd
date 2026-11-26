from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError


def test_vm_name_is_filled_from_ip_and_unique_per_organization(tmp_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_PATH", f"{tmp_path}/vm-herd.db")
    config = Config()
    config.set_main_option("script_location", "migrations")
    command.upgrade(config, "c200bed58806")
    engine = create_engine(f"sqlite:///{tmp_path}/vm-herd.db")
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO organization (id, name, title, \"order\") VALUES (1, 'truenas', 'iX', 0)"))
        connection.execute(text("INSERT INTO vm (organization_id, ip, title) VALUES (1, '192.168.0.254', 'a')"))
        connection.execute(text("INSERT INTO vm (organization_id, ip, title) VALUES (1, '192.168.0.198', 'b')"))

    command.upgrade(config, "head")

    with engine.connect() as connection:
        rows = connection.execute(text("SELECT name, ip FROM vm ORDER BY id")).all()
        assert rows == [("192.168.0.254", "192.168.0.254"), ("192.168.0.198", "192.168.0.198")]
        assert connection.execute(text("SELECT type, template, dst FROM organization")).all() == [("cattle", "*", "/")]
        provisioning = connection.execute(text("SELECT workdir, provision_state, provision_output FROM vm")).all()
        assert provisioning == [("/root/work", None, ""), ("/root/work", None, "")]
    with engine.begin() as connection, pytest.raises(IntegrityError):
        connection.execute(text("INSERT INTO vm (organization_id, name, title) VALUES (1, '192.168.0.254', 'again')"))
    with engine.begin() as connection:
        connection.execute(text("INSERT INTO vm (organization_id, name, title) VALUES (1, 'no-ip', 'no-ip')"))
