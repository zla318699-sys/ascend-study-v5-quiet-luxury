"""Identity: sign-in, sessions, workspaces, members and preferences."""

from __future__ import annotations

import base64
import secrets
import uuid
from datetime import date, datetime, timedelta
from typing import cast
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text, tuple_, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ascend_api.core import audit
from ascend_api.core.context import STAFF, AppState, Ctx, Role, Signed
from ascend_api.core.db import transaction
from ascend_api.core.guard import rate_limit
from ascend_api.core.http import ApiError, refusal
from ascend_api.core.security import MIN_PASSWORD, hash_password, new_token, token_hash, verify_password

from . import schemas
from .models import AuditEvent, Membership, Tenant, UserSettings


# ------------------------------------------------------------------ sessions
def sign_in(state: AppState, login: schemas.Login, address: str) -> str:
    """Returns the new opaque token. Every failure looks the same from outside."""
    rate_limit(state, "login-address", address, limit=30, window=timedelta(minutes=15))
    rate_limit(state, "login-identifier", login.identifier, limit=8, window=timedelta(minutes=15))
    with transaction(state.sessions) as db:
        row = db.execute(text("SELECT * FROM ascend.auth_lookup(:id)"), {"id": login.identifier}).one_or_none()
        db.rollback()
    valid = verify_password(row.password_hash if row else None, login.password.get_secret_value())
    token = new_token()
    with transaction(state.sessions) as db:
        opened = bool(valid and row and row.is_active) and bool(
            db.execute(
                text("SELECT ascend.auth_open(:user, :token, :now, :idle, :absolute)"),
                {
                    "user": row.user_id if row else None,
                    "token": token_hash(token),
                    "now": state.clock(),
                    "idle": timedelta(days=state.settings.session_idle_days),
                    "absolute": timedelta(days=state.settings.session_absolute_days),
                },
            ).scalar_one()
        )
        audit.record_auth(db, "auth.signed_in" if opened else "auth.rejected", row.user_id if row else None)
    if not opened:
        raise ApiError("invalid_credentials")
    return token


def session_view(signed: Signed) -> schemas.SessionView:
    rows = signed.db.execute(text("SELECT * FROM ascend.auth_memberships(:token)"), {"token": token_hash(signed.token)})
    who = signed.identity
    return schemas.SessionView(
        user_id=who.user_id,
        display_name=who.display_name,
        must_change_password=who.must_change_password,
        memberships=[schemas.MembershipView(**row._mapping) for row in rows],
        active_membership_id=who.membership_id,
    )


def select_membership(signed: Signed, membership_id: uuid.UUID) -> str:
    token = new_token()
    switched = signed.db.execute(
        text("SELECT ascend.auth_switch(:token, :next, :membership)"),
        {"token": token_hash(signed.token), "next": token_hash(token), "membership": membership_id},
    ).scalar_one()
    if not switched:
        raise ApiError("not_found")
    audit.record_auth(signed.db, "auth.workspace_selected", signed.identity.user_id)
    return token


def sign_out(signed: Signed) -> None:
    signed.db.execute(
        text("SELECT ascend.auth_revoke(:token, :now)"),
        {"token": token_hash(signed.token), "now": signed.now},
    )
    audit.record_auth(signed.db, "auth.signed_out", signed.identity.user_id)


def change_password(signed: Signed, change: schemas.PasswordChange) -> str:
    rate_limit(signed.app, "password-change", str(signed.identity.user_id), limit=6, window=timedelta(minutes=15))
    current = signed.db.execute(
        text("SELECT ascend.auth_password_hash(:token)"), {"token": token_hash(signed.token)}
    ).scalar_one()
    if not verify_password(current, change.current_password.get_secret_value()):
        raise ApiError("invalid_credentials")
    fresh = change.new_password.get_secret_value()
    if len(fresh) < MIN_PASSWORD or fresh == change.current_password.get_secret_value():
        raise ApiError("weak_password")
    token = new_token()
    signed.db.execute(
        text("SELECT ascend.auth_set_password(:token, :next, :hash, :now)"),
        {
            "token": token_hash(signed.token),
            "next": token_hash(token),
            "hash": hash_password(fresh),
            "now": signed.now,
        },
    )
    audit.record_auth(signed.db, "auth.credentials_changed", signed.identity.user_id)
    return token


# ------------------------------------------------------------------ members
def _member(row: Membership) -> schemas.MemberView:
    return schemas.MemberView(
        membership_id=row.id,
        display_name=row.display_name,
        role=cast(Role, row.role),
        status="active" if row.status == "active" else "suspended",
    )


def encode_cursor(*parts: str) -> str:
    return base64.urlsafe_b64encode("\x1f".join(parts).encode()).decode()


def decode_cursor(cursor: str, size: int) -> list[str]:
    try:
        parts = base64.urlsafe_b64decode(cursor.encode()).decode().split("\x1f")
    except ValueError as error:
        raise refusal("cursor", "unknown_cursor") from error
    if len(parts) != size:
        raise refusal("cursor", "unknown_cursor")
    return parts


def list_members(ctx: Ctx, role: Role | None, cursor: str | None, limit: int) -> schemas.MemberPage:
    """Row security narrows this to what the caller may see: administrators everyone, teachers their learners."""
    query = select(Membership).where(Membership.tenant_id == ctx.tenant_id)
    if role:
        query = query.where(Membership.role == role)
    if cursor:
        name, last = decode_cursor(cursor, 2)
        try:
            query = query.where(tuple_(Membership.display_name, Membership.id) > (name, uuid.UUID(last)))
        except ValueError as error:
            raise refusal("cursor", "unknown_cursor") from error
    rows = ctx.db.scalars(query.order_by(Membership.display_name, Membership.id).limit(limit + 1)).all()
    page, more = rows[:limit], len(rows) > limit
    return schemas.MemberPage(
        items=[_member(row) for row in page],
        next_cursor=encode_cursor(page[-1].display_name, str(page[-1].id)) if more else None,
    )


def member_names(ctx: Ctx, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    rows = ctx.db.execute(
        select(Membership.id, Membership.display_name).where(
            Membership.tenant_id == ctx.tenant_id, Membership.id.in_(ids)
        )
    )
    return {row.id: row.display_name for row in rows}


def members_with_role(ctx: Ctx, ids: set[uuid.UUID], role: Role) -> set[uuid.UUID]:
    """Which of these visible members hold the role and are active. Used before linking people to classes."""
    if not ids:
        return set()
    return set(
        ctx.db.scalars(
            select(Membership.id).where(
                Membership.tenant_id == ctx.tenant_id,
                Membership.id.in_(ids),
                Membership.role == role,
                Membership.status == "active",
            )
        )
    )


def active_members(ctx: Ctx, role: Role) -> set[uuid.UUID]:
    query = select(Membership.id).where(
        Membership.tenant_id == ctx.tenant_id, Membership.role == role, Membership.status == "active"
    )
    return set(ctx.db.scalars(query))


def head_count(ctx: Ctx) -> dict[Role, tuple[int, int]]:
    """role → (active, suspended)."""
    active = func.count().filter(Membership.status == "active")
    rows = ctx.db.execute(
        select(Membership.role, active, func.count() - active)
        .where(Membership.tenant_id == ctx.tenant_id)
        .group_by(Membership.role)
    )
    found = {role: (on, off) for role, on, off in rows}
    roles: tuple[Role, ...] = (*STAFF[::-1], "student")
    return {role: found.get(role, (0, 0)) for role in roles}


def add_member(ctx: Ctx, new: schemas.MemberCreate) -> schemas.MemberCreated:
    if new.role == "institution_admin" and ctx.role != "owner":
        raise ApiError("forbidden")
    temporary = secrets.token_urlsafe(12)
    try:
        with ctx.db.begin_nested():
            member_id = ctx.db.execute(
                text("SELECT ascend.auth_add_member(:identifier, :name, :role, :hash)"),
                {
                    "identifier": new.identifier,
                    "name": new.display_name,
                    "role": new.role,
                    "hash": hash_password(temporary),
                },
            ).scalar_one()
    except IntegrityError as error:
        raise ApiError("conflict") from error
    audit.record(ctx, "member.added", target=("membership", member_id), role=new.role)
    member = ctx.db.get_one(Membership, (ctx.tenant_id, member_id))
    return schemas.MemberCreated(member=_member(member), temporary_password=temporary)


def update_member(ctx: Ctx, member_id: uuid.UUID, change: schemas.MemberUpdate) -> schemas.MemberView:
    member = ctx.db.get(Membership, (ctx.tenant_id, member_id))
    if member is None:
        raise ApiError("not_found")
    protected = member.id == ctx.member_id or member.role == "owner"
    peer = "institution_admin" in {member.role, change.role} and ctx.role != "owner"
    if protected or peer:
        raise ApiError("forbidden")
    before = {"role": member.role, "status": member.status}
    changed = ctx.db.execute(
        update(Membership)
        .where(Membership.tenant_id == ctx.tenant_id, Membership.id == member_id)
        .values(role=change.role or member.role, status=change.status or member.status)
        .returning(Membership.id)
    ).scalar_one_or_none()
    if changed is None:
        raise ApiError("forbidden")
    ctx.db.execute(text("SELECT ascend.auth_revoke_member(:member, :now)"), {"member": member_id, "now": ctx.now})
    ctx.db.refresh(member)
    audit.record(
        ctx,
        "member.updated",
        target=("membership", member_id),
        before=before,
        after={"role": member.role, "status": member.status},
    )
    return _member(member)


# ------------------------------------------------------------------ tenant and audit
def tenant(ctx: Ctx) -> schemas.TenantView:
    row = ctx.db.get_one(Tenant, ctx.tenant_id)
    return schemas.TenantView(id=row.id, name=row.name, synthetic=row.synthetic)


def rename_tenant(ctx: Ctx, change: schemas.TenantUpdate) -> schemas.TenantView:
    ctx.db.execute(update(Tenant).where(Tenant.id == ctx.tenant_id).values(name=change.name))
    audit.record(ctx, "tenant.renamed", target=("tenant", ctx.tenant_id))
    ctx.db.expire_all()
    return tenant(ctx)


def audit_page(ctx: Ctx, cursor: str | None, limit: int) -> schemas.AuditPage:
    query = select(AuditEvent).where(AuditEvent.tenant_id == ctx.tenant_id)
    if cursor:
        (last,) = decode_cursor(cursor, 1)
        if not last.isdigit():
            raise refusal("cursor", "unknown_cursor")
        query = query.where(AuditEvent.id < int(last))
    rows = ctx.db.scalars(query.order_by(AuditEvent.id.desc()).limit(limit + 1)).all()
    page = rows[:limit]
    names = member_names(ctx, {row.actor_membership_id for row in page if row.actor_membership_id})
    return schemas.AuditPage(
        items=[
            schemas.AuditView(
                id=row.id,
                action=row.action,
                actor_name=names.get(row.actor_membership_id) if row.actor_membership_id else None,
                target_type=row.target_type,
                target_id=row.target_id,
                details=row.details,
                created_at=row.created_at,
            )
            for row in page
        ],
        next_cursor=encode_cursor(str(page[-1].id)) if len(rows) > limit else None,
    )


# ------------------------------------------------------------------ preferences
def load_settings(db: Session, user_id: uuid.UUID) -> schemas.UserSettings:
    row = db.get(UserSettings, user_id)
    known = schemas.UserSettings.model_fields
    return schemas.UserSettings(**{k: v for k, v in row.values.items() if k in known} if row else {})


def preferences(ctx: Ctx) -> schemas.UserSettings:
    return load_settings(ctx.db, ctx.user_id)


def save_settings(db: Session, user_id: uuid.UUID, value: schemas.UserSettings, now: datetime) -> schemas.UserSettings:
    values = value.model_dump(mode="json")
    db.execute(
        insert(UserSettings)
        .values(user_id=user_id, values=values, updated_at=now)
        .on_conflict_do_update(index_elements=[UserSettings.user_id], set_={"values": values, "updated_at": now})
    )
    return value


def local_today(ctx: Ctx, settings: schemas.UserSettings | None = None) -> date:
    """The learner's calendar day. Reviews, plans and missions all turn over at their midnight, not at UTC."""
    zone = (settings or preferences(ctx)).time_zone
    return ctx.now.astimezone(ZoneInfo(zone)).date()
