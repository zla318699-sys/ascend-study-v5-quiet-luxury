"""Declarative base, tenant keys and the row-security class that every table must declare."""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any, ClassVar, Literal

from sqlalchemy import Date, DateTime, ForeignKey, ForeignKeyConstraint, MetaData, Uuid, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

SCHEMA = "ascend"
NOW = text("now()")

# definer   reachable only through SECURITY DEFINER functions
# shared    every member of the tenant reads, staff write
# learner   the learner writes; the learner, their teachers and tenant administrators read
# private   nobody but the learner, not even staff
# custom    policies written by hand in the migration
RlsClass = Literal["definer", "shared", "learner", "private", "custom"]


class Base(DeclarativeBase):
    metadata = MetaData(
        schema=SCHEMA,
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_N_name)s",
            "pk": "pk_%(table_name)s",
        },
    )
    type_annotation_map: ClassVar[dict[Any, Any]] = {
        datetime: DateTime(timezone=True),
        date: Date(),
        uuid.UUID: Uuid(),
        dict[str, Any]: JSONB(),
        list[Any]: JSONB(),
        list[int]: JSONB(),
        list[str]: JSONB(),
    }
    rls: ClassVar[RlsClass]


class TenantRow(Base):
    """Composite primary key: a foreign key can only ever point at a row of the same tenant."""

    __abstract__ = True

    tenant_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(f"{SCHEMA}.tenants.id", ondelete="CASCADE"), primary_key=True, sort_order=-30
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4, sort_order=-20)
    created_at: Mapped[datetime] = mapped_column(server_default=NOW, sort_order=90)


class LearnerRow(TenantRow):
    """Owned by one learner. learner_id is a membership, so progress never crosses tenants."""

    __abstract__ = True

    learner_id: Mapped[uuid.UUID] = mapped_column(sort_order=-10)


def refs(*extra: Any, **targets: str) -> tuple[Any, ...]:
    """Composite foreign keys: refs(subject_id="subjects", concept_id="concepts?") — '?' means SET NULL."""
    constraints = []
    for column, target in targets.items():
        table = target.rstrip("?")
        constraints.append(
            ForeignKeyConstraint(
                ["tenant_id", column],
                [f"{SCHEMA}.{table}.tenant_id", f"{SCHEMA}.{table}.id"],
                ondelete=f"SET NULL ({column})" if target.endswith("?") else "CASCADE",
            )
        )
    return (*constraints, *extra)
