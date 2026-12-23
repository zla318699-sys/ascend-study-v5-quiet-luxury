"""One valid synthetic row per table for a tenant, derived from the models so new tables are covered at once."""

from __future__ import annotations

import os
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import psycopg
from ascend_api.core.registry import metadata
from psycopg import sql
from psycopg.types.json import Jsonb
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR

NOW = datetime(2026, 12, 21, 9, 0, tzinfo=UTC)
OVERRIDES: dict[str, dict[str, Any]] = {
    "memberships": {"role": "student", "status": "active"},
    "concepts": {"difficulty": 3, "importance": 3},
    "concept_edges": {"kind": "prerequisite"},
    "explanations": {"variant": "primary"},
    "documents": {"kind": "study_guide", "origin": "upload", "visibility": "everyone"},
    "highlights": {"start_offset": 0, "end_offset": 4, "tone": "key"},
    "questions": {"kind": "mcq", "purpose": "both", "status": "published", "difficulty": 2},
    "exams": {"kind": "mock", "status": "published", "minutes": 30},
    "exam_attempts": {"status": "graded", "submitted_by": "learner", "deadline_at": NOW + timedelta(hours=1)},
    "exam_answers": {"result": "correct", "confidence": 2},
    "study_sessions": {"mode": "focus", "status": "completed"},
    "recall_attempts": {"origin": "practice", "result": "correct", "confidence": 2},
    "mastery_states": {"state": "learning", "score": 0.5, "last_result": "correct"},
    "mistakes": {"status": "suspected", "confirmed_kind": None},
    "review_items": {"due_on": date(2026, 12, 22), "anchored_on": date(2026, 12, 21), "interval_days": 1},
    "review_logs": {"grade": "good"},
    "palace_loci": {"place": "desk"},
    "availability": {"kind": "study", "energy": "high", "start_minute": 60, "end_minute": 120},
    "exam_dates": {"priority": 1},
    "plan_items": {"kind": "learn", "status": "planned", "minutes": 30},
    "missions": {"kind": "recall", "target": 3, "progress": 0},
    "achievements": {"kind": "crystal"},
    "assignments": {"kind": "concept", "status": "published"},
    "schedule_slots": {"start_minute": 60, "end_minute": 120},
    "simulation_runs": {"status": "completed"},
    "recommendation_decisions": {"decision": "accepted"},
}
Rows = dict[str, dict[str, Any]]


def value_for(column: Any) -> Any:
    kind = column.type
    if isinstance(kind, JSONB):
        return Jsonb({})
    if isinstance(kind, (String, Text)):
        return uuid.uuid4().hex[: getattr(kind, "length", None) or 32]
    if isinstance(kind, Boolean):
        return False
    if isinstance(kind, (SmallInteger, Integer, Numeric)):
        return 1
    if isinstance(kind, DateTime):
        return NOW
    if isinstance(kind, Date):
        return NOW.date()
    if isinstance(kind, LargeBinary):
        return os.urandom(32)
    if isinstance(kind, Uuid):
        return uuid.uuid4()
    raise AssertionError(f"no sample value for {column}")


def build(table: Table, tenant_id: uuid.UUID, rows: Rows) -> dict[str, Any]:
    targets = {}
    for constraint in table.foreign_key_constraints:
        element = next(
            e for e in constraint.elements if e.parent.name != "tenant_id" or len(constraint.elements) == 1
        )
        targets[element.parent.name] = element.column.table.name
    row: dict[str, Any] = {}
    for column in table.columns:
        if column.computed is not None or column.identity is not None or isinstance(column.type, TSVECTOR):
            continue
        if column.name == "tenant_id" and table.name != "tenants":
            row[column.name] = tenant_id
        elif targets.get(column.name) == table.name:
            row[column.name] = None
        elif column.name in targets:
            row[column.name] = rows[targets[column.name]].get("id")
        elif column.name in OVERRIDES.get(table.name, {}):
            row[column.name] = OVERRIDES[table.name][column.name]
        elif column.nullable and column.server_default is None:
            row[column.name] = None
        else:
            row[column.name] = value_for(column)
    return row


def insert(connection: psycopg.Connection, table: str, row: dict[str, Any]) -> None:
    statement = sql.SQL("INSERT INTO ascend.{} ({}) VALUES ({})").format(
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, row)),
        sql.SQL(", ").join(sql.Placeholder() * len(row)),
    )
    connection.execute(statement, list(row.values()))


def fill(connection: psycopg.Connection) -> Rows:
    """Create a tenant with exactly one row in every table (two concepts, because an edge needs two ends)."""
    tenant_id, rows = uuid.uuid4(), {}
    for table in metadata.sorted_tables:
        row = build(table, tenant_id, rows)
        if table.name == "tenants":
            row["id"] = tenant_id
        if table.name == "concept_edges":
            second = {**rows["concepts"], "id": uuid.uuid4(), "code": uuid.uuid4().hex}
            insert(connection, "concepts", second)
            row["to_id"] = second["id"]
        if table.name == "question_solutions":
            row["id"] = rows["questions"]["id"]
        insert(connection, table.name, row)
        rows[table.name] = row
    return rows
