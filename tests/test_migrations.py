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
        organizations = connection.execute(text("SELECT type, template, dst, overlay FROM organization")).all()
        assert organizations == [("cattle", "*", "/", None)]
        provisioning = connection.execute(text("SELECT workdir, provision_state, provision_output FROM vm")).all()
        assert provisioning == [("/root/work", None, ""), ("/root/work", None, "")]
    with engine.begin() as connection, pytest.raises(IntegrityError):
        connection.execute(text("INSERT INTO vm (organization_id, name, title) VALUES (1, '192.168.0.254', 'again')"))
    with engine.begin() as connection:
        connection.execute(
            text("INSERT INTO vm (organization_id, name, title, \"order\") VALUES (1, 'no-ip', 'no-ip', 2)")
        )


def test_vm_order_follows_the_id_within_each_organization(tmp_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_PATH", f"{tmp_path}/vm-herd.db")
    config = Config()
    config.set_main_option("script_location", "migrations")
    command.upgrade(config, "0ef7339c3c44")
    engine = create_engine(f"sqlite:///{tmp_path}/vm-herd.db")
    with engine.begin() as connection:
        connection.execute(
            text(
                'INSERT INTO organization (id, name, title, "order", type, template, dst) '
                "VALUES (1, 'truenas', 'TrueNAS', 0, 'cattle', '*', '/'), "
                "(2, 'personal', 'Personal', 1, 'pet', '*', '/%s')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO vm (id, organization_id, name, title, workdir, provision_output) "
                "VALUES (1, 1, 'a', 'a', '/root/work', ''), (2, 2, 'b', 'b', '/root/work', ''), "
                "(3, 1, 'c', 'c', '/root/work', '')"
            )
        )

    command.upgrade(config, "head")

    with engine.connect() as connection:
        assert connection.execute(text('SELECT id, "order" FROM vm ORDER BY id')).all() == [(1, 0), (2, 0), (3, 1)]


def test_active_flags_start_false_and_go_away_on_downgrade(tmp_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_PATH", f"{tmp_path}/vm-herd.db")
    config = Config()
    config.set_main_option("script_location", "migrations")
    command.upgrade(config, "5b8d2e6f1a93")
    engine = create_engine(f"sqlite:///{tmp_path}/vm-herd.db")
    with engine.begin() as connection:
        connection.execute(
            text(
                'INSERT INTO organization (id, name, title, "order", type, template, dst) '
                "VALUES (1, 'truenas', 'TrueNAS', 0, 'cattle', '*', '/')"
            )
        )
        connection.execute(
            text(
                'INSERT INTO vm (id, organization_id, name, title, "order", workdir, provision_output) '
                "VALUES (1, 1, 'a', 'a', 0, '/root/work', '')"
            )
        )

    command.upgrade(config, "head")

    with engine.connect() as connection:
        assert connection.execute(text("SELECT active FROM organization")).all() == [(0,)]
        assert connection.execute(text("SELECT active FROM vm")).all() == [(0,)]

    command.downgrade(config, "5b8d2e6f1a93")

    with engine.connect() as connection:
        for table in ("organization", "vm"):
            columns = [row[1] for row in connection.execute(text(f"PRAGMA table_info({table})"))]
            assert "active" not in columns


def test_mounts_start_empty_and_go_away_on_downgrade(tmp_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_PATH", f"{tmp_path}/vm-herd.db")
    config = Config()
    config.set_main_option("script_location", "migrations")
    command.upgrade(config, "3b39eeb3c453")
    engine = create_engine(f"sqlite:///{tmp_path}/vm-herd.db")
    with engine.begin() as connection:
        connection.execute(
            text(
                'INSERT INTO organization (id, name, title, "order", type, template, dst) '
                "VALUES (1, 'truenas', 'TrueNAS', 0, 'cattle', '*', '/')"
            )
        )

    command.upgrade(config, "head")

    with engine.connect() as connection:
        assert connection.execute(text("SELECT mounts FROM organization")).all() == [("[]",)]

    command.downgrade(config, "3b39eeb3c453")

    with engine.connect() as connection:
        columns = [row[1] for row in connection.execute(text("PRAGMA table_info(organization)"))]
        assert "mounts" not in columns


def test_vm_template_starts_empty_and_goes_away_on_downgrade(tmp_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_PATH", f"{tmp_path}/vm-herd.db")
    config = Config()
    config.set_main_option("script_location", "migrations")
    command.upgrade(config, "9f745789fb3b")
    engine = create_engine(f"sqlite:///{tmp_path}/vm-herd.db")
    with engine.begin() as connection:
        connection.execute(
            text(
                'INSERT INTO organization (id, name, title, "order", type, template, dst) '
                "VALUES (1, 'truenas', 'TrueNAS', 0, 'cattle', '*', '/')"
            )
        )
        connection.execute(
            text(
                'INSERT INTO vm (id, organization_id, name, title, "order", workdir, provision_output) '
                "VALUES (1, 1, 'a', 'a', 0, '/root/work', '')"
            )
        )

    command.upgrade(config, "head")

    with engine.connect() as connection:
        assert connection.execute(text("SELECT template FROM vm")).all() == [("",)]

    command.downgrade(config, "9f745789fb3b")

    with engine.connect() as connection:
        columns = [row[1] for row in connection.execute(text("PRAGMA table_info(vm)"))]
        assert "template" not in columns


def test_claude_env_starts_empty_and_goes_away_on_downgrade(tmp_path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_PATH", f"{tmp_path}/vm-herd.db")
    config = Config()
    config.set_main_option("script_location", "migrations")
    command.upgrade(config, "cd4114e0e383")
    engine = create_engine(f"sqlite:///{tmp_path}/vm-herd.db")
    with engine.begin() as connection:
        connection.execute(
            text(
                'INSERT INTO organization (id, name, title, "order", type, template, dst) '
                "VALUES (1, 'truenas', 'TrueNAS', 0, 'cattle', '*', '/')"
            )
        )

    command.upgrade(config, "945fa99ed5e9")

    with engine.connect() as connection:
        assert connection.execute(text("SELECT claude_env FROM organization")).all() == [("{}",)]

    command.downgrade(config, "cd4114e0e383")

    with engine.connect() as connection:
        columns = [row[1] for row in connection.execute(text("PRAGMA table_info(organization)"))]
        assert "claude_env" not in columns


def test_claude_env_is_gone_at_head_and_comes_back_empty_on_downgrade(
    tmp_path: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DATABASE_PATH", f"{tmp_path}/vm-herd.db")
    config = Config()
    config.set_main_option("script_location", "migrations")
    command.upgrade(config, "945fa99ed5e9")
    engine = create_engine(f"sqlite:///{tmp_path}/vm-herd.db")
    with engine.begin() as connection:
        connection.execute(
            text(
                'INSERT INTO organization (id, name, title, "order", type, template, dst, claude_env) '
                "VALUES (1, 'truenas', 'TrueNAS', 0, 'cattle', '*', '/', '{\"ANTHROPIC_MODEL\": \"x\"}')"
            )
        )

    command.upgrade(config, "head")

    with engine.connect() as connection:
        columns = [row[1] for row in connection.execute(text("PRAGMA table_info(organization)"))]
        assert "claude_env" not in columns

    command.downgrade(config, "945fa99ed5e9")

    with engine.connect() as connection:
        assert connection.execute(text("SELECT claude_env FROM organization")).all() == [("{}",)]
