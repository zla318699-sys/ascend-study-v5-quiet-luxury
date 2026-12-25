"""Alembic runs only with the migrator role, and only against a database whose name is a V5 database."""

from __future__ import annotations

import os
import re

from alembic import context
from ascend_api.core.registry import metadata
from sqlalchemy import create_engine, text

DATABASE = re.compile(r"^ascend_v5_(dev|test)$")


def migrator_dsn() -> str:
    dsn: str = context.config.attributes.get("dsn") or os.environ.get("ASCEND_V5_MIGRATOR_DSN", "")
    if not dsn:
        raise SystemExit("ASCEND_V5_MIGRATOR_DSN is not set")
    return dsn


def run() -> None:
    engine = create_engine(migrator_dsn(), connect_args={"options": "-c search_path=pg_catalog"})
    with engine.connect() as connection:
        database, user = connection.execute(text("SELECT current_database(), current_user")).one()
        if not DATABASE.match(database) or user != f"{database}_migrator":
            raise SystemExit(f"Refusing to migrate database '{database}' as '{user}'.")
        connection.rollback()
        context.configure(
            connection=connection,
            target_metadata=metadata,
            version_table_schema="ascend",
            include_schemas=True,
            include_name=lambda name, kind, _parents: name == "ascend" if kind == "schema" else True,
        )
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline SQL generation is not supported; review the .sql files next to each revision.")
run()
