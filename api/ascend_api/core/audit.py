"""Audit trail. Details pass through the same redaction as logs before they are stored."""

from __future__ import annotations

import json
import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from .context import Ctx
from .logs import redact


def record(
    ctx: Ctx, action: str, *, target: tuple[str, uuid.UUID | str] | None = None, **details: Any
) -> None:
    ctx.db.execute(
        text(
            """
            INSERT INTO ascend.audit_events
              (tenant_id, actor_user_id, actor_membership_id, action, target_type, target_id, details, created_at)
            VALUES (:tenant, :user, :member, :action, :kind, :target, CAST(:details AS jsonb), :now)
            """
        ),
        {
            "tenant": ctx.tenant_id,
            "user": ctx.user_id,
            "member": ctx.member_id,
            "action": action,
            "kind": target[0] if target else None,
            "target": str(target[1]) if target else None,
            "details": json.dumps(redact(details), ensure_ascii=False, default=str),
            "now": ctx.now,
        },
    )


def record_auth(db: Session, action: str, user_id: uuid.UUID | None, **details: Any) -> None:
    db.execute(
        text("SELECT ascend.audit_auth(:action, :user, CAST(:details AS jsonb))"),
        {"action": action, "user": user_id, "details": json.dumps(redact(details), ensure_ascii=False)},
    )
