from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, Index, SmallInteger, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ascend_api.core.models import LearnerRow, refs


class SimulationRun(LearnerRow):
    __tablename__ = "simulation_runs"
    rls = "learner"

    lab_id: Mapped[str] = mapped_column(String(40))
    scenario_id: Mapped[str] = mapped_column(String(60))
    inputs: Mapped[dict[str, Any]]
    status: Mapped[str] = mapped_column(String(10))
    predictions_total: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    predictions_correct: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    started_at: Mapped[datetime]
    completed_at: Mapped[datetime | None]

    __table_args__ = refs(
        CheckConstraint("status IN ('running','completed')", name="status"),
        CheckConstraint("predictions_correct BETWEEN 0 AND predictions_total", name="predictions"),
        Index(None, "tenant_id", "learner_id", "started_at"),
        learner_id="memberships",
    )


class SimulationEvent(LearnerRow):
    __tablename__ = "simulation_events"
    rls = "learner"

    run_id: Mapped[uuid.UUID]
    sequence: Mapped[int]
    kind: Mapped[str] = mapped_column(String(24))
    payload: Mapped[dict[str, Any]]
    at: Mapped[datetime]

    __table_args__ = refs(
        UniqueConstraint("tenant_id", "run_id", "sequence"),
        learner_id="memberships",
        run_id="simulation_runs",
    )
