"""Database tests run only against the disposable, explicitly marked test database.

Set ASCEND_V5_ENABLE_TEST_DB=1 and the two test DSNs. Nothing here ever falls back to another database, and
a missing database is an error, not a skip, once the opt-in is set.
"""

from __future__ import annotations

import os
import random
import traceback
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from ascend_api.core.config import Settings
from ascend_api.core.http import handle_unexpected_error
from ascend_api.core.security import hash_password
from ascend_api.main import create_app
from ascend_api.modules.identity.models import Tenant
from ascend_api.seed.curriculum import Curriculum, write_curriculum
from ascend_api.seed.learner import right_answer, wrong_answer
from fastapi import Request, Response
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = "https://study.test"
PASSWORD = "synthetic-test-password"
PASSWORD_HASH = hash_password(PASSWORD)
MARKER = "ascend-v5-test-only"


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if os.environ.get("ASCEND_V5_ENABLE_TEST_DB") == "1":
        return
    skip = pytest.mark.skip(reason="needs ASCEND_V5_ENABLE_TEST_DB=1 and the disposable test database")
    for item in items:
        if "database" in getattr(item, "fixturenames", ()):
            item.add_marker(skip)


def dsn(name: str) -> str:
    value = os.environ.get(name, "")
    if not value:
        pytest.fail(f"{name} is required when ASCEND_V5_ENABLE_TEST_DB=1")
    return value


def connect(url: str) -> psycopg.Connection:
    return psycopg.connect(make_url(url).set(drivername="postgresql").render_as_string(hide_password=False))


@dataclass(frozen=True)
class Database:
    app_dsn: str = field(repr=False)
    migrator_dsn: str = field(repr=False)

    def admin(self) -> psycopg.Connection:
        return connect(self.migrator_dsn)

    def app(self) -> psycopg.Connection:
        return connect(self.app_dsn)


@pytest.fixture(scope="session")
def database() -> Database:
    db = Database(dsn("ASCEND_V5_TEST_DSN"), dsn("ASCEND_V5_TEST_MIGRATOR_DSN"))
    with db.admin() as connection:
        row = connection.execute(
            "SELECT current_database(), current_user, current_setting('ascend.test_marker', true)"
        ).fetchone()
        assert row == ("ascend_v5_test", "ascend_v5_test_migrator", MARKER), "refusing: not the test database"
        connection.execute("DROP SCHEMA IF EXISTS ascend CASCADE")
        connection.execute("CREATE SCHEMA ascend")
    config = Config(str(ROOT / "api" / "alembic.ini"))
    config.attributes["dsn"] = db.migrator_dsn
    command.upgrade(config, "head")
    return db


@dataclass
class Clock:
    now: datetime = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def advance(self, **delta: float) -> None:
        self.now += timedelta(**delta)


@dataclass
class Person:
    """A signed-in browser: keeps cookies, sends Origin and refreshes its CSRF token when the session changes."""

    client: TestClient
    member_id: uuid.UUID
    tenant_id: uuid.UUID
    identifier: str
    csrf: str = ""
    extra: dict[str, str] = field(default_factory=dict)

    def refresh(self) -> None:
        self.csrf = self.client.get("/api/v1/auth/csrf").json()["csrf_token"]

    def headers(self) -> dict[str, str]:
        return {"Origin": ORIGIN, "X-CSRF-Token": self.csrf, **self.extra}

    def request(self, method: str, path: str, **kwargs: object):
        headers = {**self.headers(), **kwargs.pop("headers", {})}  # type: ignore[dict-item]
        return self.client.request(method, f"/api/v1{path}", headers=headers, **kwargs)  # type: ignore[arg-type]

    def get(self, path: str, **kwargs: object):
        return self.request("GET", path, **kwargs)

    def post(self, path: str, json: object = None, **kwargs: object):
        return self.request("POST", path, json=json, **kwargs)

    def put(self, path: str, json: object = None, **kwargs: object):
        return self.request("PUT", path, json=json, **kwargs)

    def patch(self, path: str, json: object = None, **kwargs: object):
        return self.request("PATCH", path, json=json, **kwargs)

    def delete(self, path: str, **kwargs: object):
        return self.request("DELETE", path, **kwargs)

    def sign_in(self, password: str = PASSWORD) -> None:
        self.refresh()
        response = self.post("/auth/login", {"identifier": self.identifier, "password": password})
        assert response.status_code == 204, response.text
        self.refresh()


class World:
    """Factory for synthetic tenants and people. Uses the migrator role, exactly like the operator CLI."""

    def __init__(self, database: Database, make_client: Callable[[], TestClient]) -> None:
        self.database, self.make_client = database, make_client

    def tenant(self, name: str = "معهد تجريبي") -> uuid.UUID:
        tenant_id = uuid.uuid4()
        with self.database.admin() as connection:
            connection.execute(
                "INSERT INTO ascend.tenants (id, name, slug, synthetic) VALUES (%s, %s, %s, true)",
                (tenant_id, name, f"t-{tenant_id.hex[:12]}"),
            )
        return tenant_id

    def person(self, tenant_id: uuid.UUID, role: str = "student", *, name: str = "", signed_in: bool = True) -> Person:
        user_id, member_id = uuid.uuid4(), uuid.uuid4()
        identifier = f"{role}-{user_id.hex[:12]}@synthetic.test"
        with self.database.admin() as connection:
            connection.execute(
                "INSERT INTO ascend.users (id, identifier, display_name, password_hash) VALUES (%s, %s, %s, %s)",
                (user_id, identifier, name or role, PASSWORD_HASH),
            )
            connection.execute(
                "INSERT INTO ascend.memberships (tenant_id, id, user_id, display_name, role)"
                " VALUES (%s, %s, %s, %s, %s)",
                (tenant_id, member_id, user_id, name or role, role),
            )
        person = Person(self.make_client(), member_id, tenant_id, identifier)
        if signed_in:
            person.sign_in()
        return person

    def join(self, person: Person, tenant_id: uuid.UUID, role: str) -> uuid.UUID:
        member_id = uuid.uuid4()
        with self.database.admin() as connection:
            connection.execute(
                "INSERT INTO ascend.memberships (tenant_id, id, user_id, display_name, role)"
                " SELECT %s, %s, id, display_name, %s FROM ascend.users WHERE identifier = %s",
                (tenant_id, member_id, role, person.identifier),
            )
        return member_id


@pytest.fixture
def clock() -> Clock:
    return Clock()


@pytest.fixture
def settings(database: Database, tmp_path: Path) -> Settings:
    return Settings(
        environment="test",
        app_dsn=SecretStr(database.app_dsn),
        secret_key=SecretStr("ab" * 32),
        allowed_origins=frozenset({ORIGIN}),
        storage_dir=tmp_path / "storage",
        web_dist=tmp_path / "no-web",
        pool_size=2,
    )


@pytest.fixture
def make_client(settings: Settings, clock: Clock) -> Iterator[Callable[[], TestClient]]:
    app = create_app(settings, clock)
    with TestClient(app, base_url=ORIGIN):
        yield lambda: TestClient(app, base_url=ORIGIN, raise_server_exceptions=False)


@pytest.fixture
def world(database: Database, make_client: Callable[[], TestClient]) -> Iterator[World]:
    with database.admin() as connection:
        connection.execute("DELETE FROM ascend.rate_limits")
    yield World(database, make_client)


@dataclass(frozen=True)
class School:
    """A synthetic institution with the whole demo curriculum. Shared by tests that only read content."""

    tenant_id: uuid.UUID
    made: Curriculum

    def concept(self, code: str) -> str:
        return str(self.made.concepts[code])

    def subject(self, code: str) -> str:
        return str(self.made.subjects[code])

    def question(self, code: str) -> str:
        return str(self.made.questions[code])

    def right(self, question: dict) -> dict:
        return right_answer(self.made.keys[uuid.UUID(question["id"])]).model_dump(mode="json")

    def wrong(self, question: dict) -> dict:
        rng = random.Random(question["id"])
        return wrong_answer(self.made.keys[uuid.UUID(question["id"])], rng).model_dump(mode="json")


def build_school(database: Database) -> School:
    tenant_id = uuid.uuid4()
    engine = create_engine(database.migrator_dsn)
    with Session(engine) as db, db.begin():
        db.add(Tenant(id=tenant_id, name="معهد الاختبار", slug=f"s-{tenant_id.hex[:12]}", synthetic=True))
        db.flush()
        made = write_curriculum(db, tenant_id, Clock.now)
    engine.dispose()
    return School(tenant_id, made)


@pytest.fixture(scope="session")
def school(database: Database) -> School:
    return build_school(database)


@pytest.fixture
def own_school(database: Database) -> School:
    """For tests that change content or read institution-wide numbers."""
    return build_school(database)


@pytest.fixture(autouse=True)
def show_server_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    """The product logs only an error id and type. A failing test needs the traceback."""

    async def handler(request: Request, error: Exception) -> Response:
        traceback.print_exception(error)
        return await handle_unexpected_error(request, error)

    monkeypatch.setattr("ascend_api.main.handle_unexpected_error", handler)
