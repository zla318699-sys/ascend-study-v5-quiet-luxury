"""Tenant isolation proven on direct connections with the application role, not only through the API."""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import psycopg
import pytest
from ascend_api.core.models import Base
from ascend_api.core.registry import metadata
from conftest import Database
from psycopg import sql
from rows import Rows, build, fill, insert

TENANT_TABLES = sorted(t.name for t in metadata.sorted_tables if "tenant_id" in t.columns)
RLS = {m.class_.__tablename__: m.class_.rls for m in Base.registry.mappers}
LEARNER_TABLES = sorted(name for name, kind in RLS.items() if kind in {"learner", "private"})
DEFINER_TABLES = sorted(name for name, kind in RLS.items() if kind == "definer")


@pytest.fixture(scope="module")
def tenants(database: Database) -> tuple[Rows, Rows]:
    with database.admin() as connection:
        return fill(connection), fill(connection)


@pytest.fixture
def app(database: Database) -> Iterator[psycopg.Connection]:
    with database.app() as connection:
        yield connection
        connection.rollback()


def become(connection: psycopg.Connection, rows: Rows, role: str, member: uuid.UUID | None = None) -> None:
    values = {
        "app.tenant_id": rows["tenants"]["id"],
        "app.membership_id": member or rows["memberships"]["id"],
        "app.user_id": rows["users"]["id"],
        "app.role": role,
    }
    for name, value in values.items():
        connection.execute("SELECT set_config(%s, %s, true)", (name, str(value)))


def count(connection: psycopg.Connection, table: str, tenant: uuid.UUID) -> int:
    query = sql.SQL("SELECT count(*) FROM ascend.{} WHERE tenant_id = %s").format(sql.Identifier(table))
    row = connection.execute(query, (tenant,)).fetchone()
    assert row is not None
    return int(row[0])


def test_application_role_is_unprivileged(app: psycopg.Connection) -> None:
    role = app.execute(
        "SELECT rolsuper, rolbypassrls, rolcreaterole, rolcreatedb FROM pg_roles WHERE rolname = current_user"
    ).fetchone()
    assert role == (False, False, False, False)
    owned = app.execute(
        "SELECT count(*) FROM pg_class c JOIN pg_roles r ON r.oid = c.relowner WHERE r.rolname = current_user"
    ).fetchone()
    assert owned == (0,)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app.execute("CREATE TABLE ascend.intruder (id int)")


def test_every_table_forces_row_security_and_matches_its_declared_class(database: Database) -> None:
    with database.admin() as connection:
        tables = connection.execute(
            "SELECT c.relname, c.relrowsecurity AND c.relforcerowsecurity FROM pg_class c"
            " WHERE c.relnamespace = 'ascend'::regnamespace AND c.relkind = 'r' AND c.relname <> 'alembic_version'"
        ).fetchall()
        policies: dict[str, set[str]] = {}
        for table, policy in connection.execute(
            "SELECT tablename, policyname FROM pg_policies WHERE schemaname = 'ascend'"
        ):
            policies.setdefault(table, set()).add(policy)
    assert dict(tables) == dict.fromkeys(RLS, True)
    expected = {"shared": "read_all", "learner": "read_visible", "private": "private_rows"}
    for table, kind in RLS.items():
        assert "maintenance" in policies[table]
        if kind in expected:
            assert expected[kind] in policies[table], table
        if kind == "definer":
            assert policies[table] == {"maintenance", "definer_access"}


def test_privileged_functions_pin_their_search_path_and_exclude_public(database: Database) -> None:
    with database.admin() as connection:
        functions = connection.execute(
            "SELECT proname, prosecdef, proconfig, array_to_string(proacl, ',') FROM pg_proc"
            " WHERE pronamespace = 'ascend'::regnamespace"
        ).fetchall()
    assert len(functions) > 20
    for name, definer, config, acl in functions:
        assert acl and not any(entry.startswith("=") for entry in acl.split(",")), (
            f"PUBLIC can execute {name}"
        )
        if definer:
            assert config == ["search_path=pg_catalog, pg_temp"], name


@pytest.mark.parametrize("table", DEFINER_TABLES)
def test_credentials_are_unreachable_for_the_application(app: psycopg.Connection, table: str) -> None:
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        app.execute(sql.SQL("SELECT * FROM ascend.{}").format(sql.Identifier(table)))


@pytest.mark.parametrize("table", TENANT_TABLES)
def test_without_context_nothing_is_visible(
    app: psycopg.Connection, tenants: tuple[Rows, Rows], table: str
) -> None:
    assert count(app, table, tenants[0]["tenants"]["id"]) == 0


@pytest.mark.parametrize("role", ["student", "teacher", "institution_admin", "owner"])
@pytest.mark.parametrize("table", TENANT_TABLES)
def test_cross_tenant_crud_is_impossible(
    app: psycopg.Connection, tenants: tuple[Rows, Rows], table: str, role: str
) -> None:
    victim, attacker = tenants
    target = victim["tenants"]["id"]
    become(app, attacker, role)
    name = sql.Identifier(table)
    assert count(app, table, target) == 0

    for statement in (
        sql.SQL("UPDATE ascend.{} SET tenant_id = tenant_id WHERE tenant_id = %s").format(name),
        sql.SQL("UPDATE ascend.{} SET tenant_id = %s").format(name),
        sql.SQL("DELETE FROM ascend.{} WHERE tenant_id = %s").format(name),
    ):
        try:
            with app.transaction():
                assert app.execute(statement, (target,)).rowcount == 0
        except (psycopg.errors.InsufficientPrivilege, psycopg.errors.ForeignKeyViolation):
            pass

    foreign = build(metadata.tables[f"ascend.{table}"], target, victim)
    with (
        pytest.raises((psycopg.errors.InsufficientPrivilege, psycopg.errors.CheckViolation)),
        app.transaction(),
    ):
        insert(app, table, foreign)


def test_a_row_cannot_reference_another_tenant(database: Database, tenants: tuple[Rows, Rows]) -> None:
    """Even the schema owner cannot link tenants: foreign keys carry the tenant."""
    first, second = tenants
    row = build(metadata.tables["ascend.chapters"], first["tenants"]["id"], first)
    row["subject_id"] = second["subjects"]["id"]
    with database.admin() as connection, pytest.raises(psycopg.errors.ForeignKeyViolation):
        insert(connection, "chapters", row)


@pytest.mark.parametrize("table", LEARNER_TABLES)
def test_a_classmate_sees_and_changes_nothing(
    app: psycopg.Connection, tenants: tuple[Rows, Rows], table: str
) -> None:
    rows = tenants[0]
    become(app, rows, "student", member=uuid.uuid4())
    assert count(app, table, rows["tenants"]["id"]) == 0
    become(app, rows, "student")
    assert count(app, table, rows["tenants"]["id"]) == 1


def test_private_study_material_is_hidden_from_every_staff_role(
    app: psycopg.Connection, tenants: tuple[Rows, Rows]
) -> None:
    rows = tenants[0]
    private = [name for name, kind in RLS.items() if kind == "private"]
    assert {"notes", "highlights", "mindmap_nodes", "palace_loci"} == set(private)
    for role in ("teacher", "institution_admin", "owner"):
        become(app, rows, role, member=uuid.uuid4())
        assert [count(app, table, rows["tenants"]["id"]) for table in private] == [0, 0, 0, 0]


def test_context_never_outlives_its_transaction(app: psycopg.Connection, tenants: tuple[Rows, Rows]) -> None:
    for finish in (app.commit, app.rollback):
        become(app, tenants[0], "owner")
        assert count(app, "subjects", tenants[0]["tenants"]["id"]) == 1
        finish()
        assert count(app, "subjects", tenants[0]["tenants"]["id"]) == 0


def test_history_is_append_only(app: psycopg.Connection, tenants: tuple[Rows, Rows]) -> None:
    become(app, tenants[0], "owner")
    for table in (
        "audit_events",
        "review_logs",
        "simulation_events",
        "achievements",
        "recommendation_decisions",
    ):
        for verb in ("DELETE FROM ascend.{}", "UPDATE ascend.{} SET created_at = now()"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege), app.transaction():
                app.execute(sql.SQL(verb).format(sql.Identifier(table)))


def test_models_and_migrations_agree(database: Database) -> None:
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from sqlalchemy import create_engine

    # With ascend on the search path, reflection would report its tables as schema-less.
    engine = create_engine(database.migrator_dsn, connect_args={"options": "-c search_path=pg_catalog"})
    with engine.connect() as connection:
        context = MigrationContext.configure(
            connection,
            opts={
                "include_schemas": True,
                "include_name": lambda name, kind, _p: (
                    name == "ascend" if kind == "schema" else name != "alembic_version"
                ),
                "compare_type": True,
                "compare_server_default": False,
            },
        )
        difference = compare_metadata(context, metadata)
    engine.dispose()
    assert difference == []
