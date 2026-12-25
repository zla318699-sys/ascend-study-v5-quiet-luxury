from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, Index, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from ascend_api.core.models import LearnerRow, refs


class StrategyProfile(LearnerRow):
    __tablename__ = "strategy_profiles"
    rls = "learner"

    values: Mapped[dict[str, Any]]
    updated_at: Mapped[datetime]

    __table_args__ = refs(UniqueConstraint("tenant_id", "learner_id"), learner_id="memberships")


class RecommendationDecision(LearnerRow):
    """What CORTEX suggested, why, and what the learner decided. Dismissed advice stays quiet until it expires."""

    __tablename__ = "recommendation_decisions"
    rls = "learner"

    code: Mapped[str] = mapped_column(String(120))
    engine: Mapped[str] = mapped_column(String(16))
    decision: Mapped[str] = mapped_column(String(10))
    snapshot: Mapped[dict[str, Any]]
    learner_note: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime]
    quiet_until: Mapped[datetime | None]

    __table_args__ = refs(
        CheckConstraint("decision IN ('accepted','dismissed','snoozed')", name="decision"),
        Index(None, "tenant_id", "learner_id", "at"),
        learner_id="memberships",
    )
