from pathlib import Path
from types import SimpleNamespace

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.pool import NullPool

import app.main  # noqa: F401  (loads every model into Base.metadata)
from app.database.base import Base

ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"
FIRST_REVISION = "ae048437544a"


@pytest.fixture
def database(tmp_path):
    path = tmp_path / "migration-test.db"
    url = f"sqlite:///{path.as_posix()}"

    config = Config(str(ALEMBIC_INI))
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))

    engine = create_engine(url, poolclass=NullPool)

    return SimpleNamespace(config=config, engine=engine)


def current_revision(database):
    with database.engine.connect() as connection:
        return MigrationContext.configure(connection).get_current_revision()


def test_there_is_exactly_one_migration_head(database):
    heads = ScriptDirectory.from_config(database.config).get_heads()

    assert len(heads) == 1


def test_an_empty_database_upgrades_to_the_latest_revision(database):
    command.upgrade(database.config, "head")

    latest = ScriptDirectory.from_config(database.config).get_current_head()

    assert current_revision(database) == latest


def test_the_migrated_schema_matches_the_models(database):
    command.upgrade(database.config, "head")

    with database.engine.connect() as connection:
        differences = compare_metadata(
            MigrationContext.configure(connection),
            Base.metadata,
        )

    assert differences == []


def test_password_hash_is_required_after_migration(database):
    command.upgrade(database.config, "head")

    columns = {
        column["name"]: column
        for column in inspect(database.engine).get_columns("users")
    }

    assert columns["password_hash"]["nullable"] is False


def test_existing_users_get_a_placeholder_hash(database):
    command.upgrade(database.config, FIRST_REVISION)

    with database.engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (email, full_name) "
                "VALUES ('old@example.com', 'Old User')"
            )
        )

    command.upgrade(database.config, "head")

    with database.engine.connect() as connection:
        rows = connection.execute(
            text("SELECT email, password_hash FROM users")
        ).all()

    assert [tuple(row) for row in rows] == [
        ("old@example.com", "MIGRATION_REQUIRED")
    ]


def test_a_partial_earlier_attempt_keeps_real_hashes(database):
    command.upgrade(database.config, FIRST_REVISION)

    with database.engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(255)")
        )
        connection.execute(
            text(
                "INSERT INTO users (email, full_name, password_hash) "
                "VALUES ('kept@example.com', 'Kept User', 'real-hash')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO users (email, full_name) "
                "VALUES ('empty@example.com', 'Empty User')"
            )
        )

    command.upgrade(database.config, "head")

    with database.engine.connect() as connection:
        rows = connection.execute(
            text("SELECT email, password_hash FROM users")
        ).all()

    assert {email: stored for email, stored in rows} == {
        "kept@example.com": "real-hash",
        "empty@example.com": "MIGRATION_REQUIRED",
    }


def test_upgrading_twice_is_harmless(database):
    command.upgrade(database.config, "head")
    command.upgrade(database.config, "head")

    latest = ScriptDirectory.from_config(database.config).get_current_head()

    assert current_revision(database) == latest


def test_closed_at_migration_round_trip(database):
    command.upgrade(database.config, "7383a679b710")
    assert current_revision(database) == "7383a679b710"
    columns = {
        column["name"]
        for column in inspect(database.engine).get_columns("opportunities")
    }
    assert "closed_at" in columns

    command.downgrade(database.config, "-1")
    assert current_revision(database) == "c25c2402ef48"
    columns = {
        column["name"]
        for column in inspect(database.engine).get_columns("opportunities")
    }
    assert "closed_at" not in columns

    command.upgrade(database.config, "7383a679b710")
    assert current_revision(database) == "7383a679b710"
    columns = {
        column["name"]
        for column in inspect(database.engine).get_columns("opportunities")
    }
    assert "closed_at" in columns


def test_deadline_migration_round_trip(database):
    command.upgrade(database.config, "8df24035728c")
    assert current_revision(database) == "8df24035728c"
    columns = {
        column["name"]
        for column in inspect(database.engine).get_columns("applications")
    }
    assert "deadline" in columns

    command.downgrade(database.config, "-1")
    assert current_revision(database) == "7383a679b710"
    columns = {
        column["name"]
        for column in inspect(database.engine).get_columns("applications")
    }
    assert "deadline" not in columns

    command.upgrade(database.config, "8df24035728c")
    assert current_revision(database) == "8df24035728c"
    columns = {
        column["name"]
        for column in inspect(database.engine).get_columns("applications")
    }
    assert "deadline" in columns


def test_refresh_tokens_migration_round_trip(database):
    command.upgrade(database.config, "6ab5ca17bcb9")
    assert current_revision(database) == "6ab5ca17bcb9"
    assert "refresh_tokens" in inspect(database.engine).get_table_names()

    command.downgrade(database.config, "-1")
    assert current_revision(database) == "8df24035728c"
    assert "refresh_tokens" not in inspect(database.engine).get_table_names()

    command.upgrade(database.config, "6ab5ca17bcb9")
    assert current_revision(database) == "6ab5ca17bcb9"
    assert "refresh_tokens" in inspect(database.engine).get_table_names()


def test_notification_preferences_migration_round_trip(database):
    command.upgrade(database.config, "46c7a0716358")
    assert current_revision(database) == "46c7a0716358"
    assert "notification_preferences" in inspect(database.engine).get_table_names()

    command.downgrade(database.config, "-1")
    assert current_revision(database) == "6ab5ca17bcb9"
    assert "notification_preferences" not in inspect(database.engine).get_table_names()

    command.upgrade(database.config, "46c7a0716358")
    assert current_revision(database) == "46c7a0716358"
    assert "notification_preferences" in inspect(database.engine).get_table_names()


def test_is_admin_migration_round_trip(database):
    command.upgrade(database.config, "c942ddb6b8fd")
    assert current_revision(database) == "c942ddb6b8fd"
    columns = {
        column["name"]
        for column in inspect(database.engine).get_columns("users")
    }
    assert "is_admin" in columns

    command.downgrade(database.config, "-1")
    assert current_revision(database) == "46c7a0716358"
    columns = {
        column["name"]
        for column in inspect(database.engine).get_columns("users")
    }
    assert "is_admin" not in columns

    command.upgrade(database.config, "c942ddb6b8fd")
    assert current_revision(database) == "c942ddb6b8fd"
    columns = {
        column["name"]
        for column in inspect(database.engine).get_columns("users")
    }
    assert "is_admin" in columns