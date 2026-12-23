"""Engine and transaction-scoped tenant context.

Context lives in transaction-local settings, so it disappears at COMMIT or ROLLBACK and can never follow a
pooled connection into another request. Row-level security reads the same settings.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings


def build_engine(settings: Settings) -> Engine:
    return create_engine(
        settings.app_dsn.get_secret_value(),
        pool_size=settings.pool_size,
        max_overflow=settings.pool_size,
        pool_pre_ping=True,
        pool_recycle=1800,
        hide_parameters=True,  # a failed statement must not write a learner's answer to the log
        connect_args={"application_name": "ascend-v5-api"},
    )


def build_sessions(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)


@contextmanager
def transaction(sessions: sessionmaker[Session]) -> Iterator[Session]:
    """One unit of work: commit on success, roll back on any error."""
    with sessions() as session, session.begin():
        yield session


def assert_unprivileged(engine: Engine) -> None:
    """Refuse to serve if the API was given an owner or superuser connection."""
    with engine.connect() as connection:
        row = connection.execute(
            text(
                """
                SELECT r.rolsuper, r.rolbypassrls,
                       EXISTS (SELECT 1 FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                               WHERE n.nspname = 'ascend' AND c.relowner = r.oid) AS owns_tables
                FROM pg_roles r WHERE r.rolname = current_user
                """
            )
        ).one()
    if row.rolsuper or row.rolbypassrls or row.owns_tables:
        raise RuntimeError("The API must connect as the non-owner application role.")
