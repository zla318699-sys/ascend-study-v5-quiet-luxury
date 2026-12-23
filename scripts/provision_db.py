"""Create the least-privilege database roles. Run once per database with the bootstrap superuser.

bootstrap  superuser that the container creates; used here and nowhere else
migrator   owns the schema and runs Alembic plus the operator CLI
app        what the API connects as: owns nothing, no BYPASSRLS, no DDL
runtime    NOLOGIN group that carries the app's grants, so migrations never name an environment
maintenance NOLOGIN group that carries the operator CLI's row access
definer    NOLOGIN owner of the few SECURITY DEFINER functions
"""

from __future__ import annotations

import argparse
import os
import sys
import time

import psycopg
from psycopg import sql
from sqlalchemy.engine import make_url

TARGETS = {
    "dev": ("ASCEND_V5_DEV_BOOTSTRAP_PASSWORD", "ASCEND_V5_APP_DSN", "ASCEND_V5_MIGRATOR_DSN"),
    "test": ("ASCEND_V5_TEST_BOOTSTRAP_PASSWORD", "ASCEND_V5_TEST_DSN", "ASCEND_V5_TEST_MIGRATOR_DSN"),
}
GROUPS = ("ascend_v5_runtime", "ascend_v5_maintenance", "ascend_v5_definer")


def require(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        raise SystemExit(f"{name} is not set")
    return value


def connect(host: str, port: int, database: str, user: str, password: str) -> psycopg.Connection:
    deadline = time.monotonic() + 60
    while True:
        try:
            return psycopg.connect(
                host=host, port=port, dbname=database, user=user, password=password, autocommit=True
            )
        except psycopg.OperationalError:
            if time.monotonic() > deadline:
                raise
            time.sleep(1)


def provision(target: str) -> None:
    bootstrap_key, app_key, migrator_key = TARGETS[target]
    app, migrator = make_url(require(app_key)), make_url(require(migrator_key))
    names = (f"ascend_v5_{target}", f"ascend_v5_{target}_app", f"ascend_v5_{target}_migrator")
    if (app.database, app.username, migrator.username) != names or migrator.database != app.database:
        raise SystemExit("The DSNs do not point at the expected V5 database and roles; nothing was changed.")
    if not (app.host and app.port and app.password and migrator.password):
        raise SystemExit("The DSNs need a host, a port and passwords.")
    database, app_role, migrator_role = names
    with connect(
        app.host, app.port, database, f"ascend_v5_{target}_bootstrap", require(bootstrap_key)
    ) as connection:
        for group in GROUPS:
            ensure_role(connection, group, "NOLOGIN", None)
        ensure_role(connection, app_role, "LOGIN", str(app.password))
        ensure_role(connection, migrator_role, "LOGIN", str(migrator.password))
        identifiers = {
            "db": sql.Identifier(database),
            "app": sql.Identifier(app_role),
            "migrator": sql.Identifier(migrator_role),
        }
        for statement in (
            "GRANT ascend_v5_runtime TO {app}",
            "GRANT ascend_v5_maintenance, ascend_v5_definer TO {migrator}",
            "REVOKE ALL ON DATABASE {db} FROM PUBLIC",
            "GRANT CONNECT ON DATABASE {db} TO {app}, {migrator}",
            "REVOKE ALL ON SCHEMA public FROM PUBLIC",
            "CREATE SCHEMA IF NOT EXISTS ascend AUTHORIZATION {migrator}",
            "ALTER ROLE {app} SET search_path = ascend, pg_catalog",
            "ALTER ROLE {migrator} SET search_path = ascend, pg_catalog",
            "ALTER ROLE {app} SET statement_timeout = '15s'",
            "ALTER ROLE {app} SET idle_in_transaction_session_timeout = '30s'",
        ):
            connection.execute(sql.SQL(statement).format(**identifiers))
        if target == "test":  # the harness rebuilds the schema from scratch; development never needs this
            connection.execute(sql.SQL("GRANT CREATE ON DATABASE {db} TO {migrator}").format(**identifiers))
    print(f"Roles ready on {database}: {app_role} (non-owner), {migrator_role} (schema owner).")


def ensure_role(connection: psycopg.Connection, name: str, login: str, password: str | None) -> None:
    role = sql.Identifier(name)
    exists = connection.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,)).fetchone()
    if not exists:
        connection.execute(sql.SQL("CREATE ROLE {}").format(role))
    connection.execute(
        sql.SQL(
            "ALTER ROLE {} WITH NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS " + login
        ).format(role)
    )
    if password is not None:
        connection.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(role, sql.Literal(password)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("target", choices=sorted(TARGETS))
    provision(parser.parse_args().target)
    sys.exit(0)
