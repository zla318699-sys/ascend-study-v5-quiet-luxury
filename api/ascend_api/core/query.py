"""Tenant-scoped selects. Row security already enforces this; the explicit filter is the second lock."""

from __future__ import annotations

import uuid

from sqlalchemy import Select, select

from .context import Ctx
from .http import ApiError
from .models import LearnerRow, TenantRow


def within[T: TenantRow](ctx: Ctx, model: type[T]) -> Select[T]:
    return select(model).where(model.tenant_id == ctx.tenant_id)


def mine[T: LearnerRow](ctx: Ctx, model: type[T]) -> Select[T]:
    return within(ctx, model).where(model.learner_id == ctx.member_id)


def find[T: TenantRow](ctx: Ctx, model: type[T], row_id: uuid.UUID) -> T:
    """A row of another tenant, another learner or nowhere at all gives the same answer: not found."""
    row = ctx.db.get(model, (ctx.tenant_id, row_id))
    if row is None:
        raise ApiError("not_found")
    return row


def find_mine[T: LearnerRow](ctx: Ctx, model: type[T], row_id: uuid.UUID, *, lock: bool = False) -> T:
    query = mine(ctx, model).where(model.id == row_id)
    row = ctx.db.scalars(query.with_for_update() if lock else query).one_or_none()
    if row is None:
        raise ApiError("not_found")
    return row
