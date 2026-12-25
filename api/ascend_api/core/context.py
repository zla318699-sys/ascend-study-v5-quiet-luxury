"""Request context: who is asking, inside which tenant, in one database transaction."""

from __future__ import annotations

import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal, cast

from fastapi import Depends, Request
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session, sessionmaker

from .config import Settings
from .db import transaction
from .events import EventBus
from .http import ApiError
from .security import token_hash

Role = Literal["student", "teacher", "institution_admin", "owner"]
STAFF: tuple[Role, ...] = ("teacher", "institution_admin", "owner")
ADMINS: tuple[Role, ...] = ("institution_admin", "owner")
SESSION_COOKIE = "__Host-ascend-v5"


def system_clock() -> datetime:
    return datetime.now(UTC)


@dataclass(slots=True)
class AppState:
    settings: Settings
    engine: Engine
    sessions: sessionmaker[Session]
    bus: EventBus = field(default_factory=EventBus)
    clock: Callable[[], datetime] = system_clock


@dataclass(frozen=True, slots=True)
class Identity:
    """A live session. membership_id is None until the person has chosen a workspace."""

    session_id: uuid.UUID
    user_id: uuid.UUID
    display_name: str
    must_change_password: bool
    tenant_id: uuid.UUID | None
    membership_id: uuid.UUID | None
    role: Role | None


@dataclass(frozen=True, slots=True)
class Signed:
    db: Session
    now: datetime
    app: AppState
    token: str
    identity: Identity


@dataclass(frozen=True, slots=True)
class Ctx:
    """Everything a service needs. Tenant and member come from the server session, never from the request."""

    db: Session
    now: datetime
    app: AppState
    user_id: uuid.UUID
    tenant_id: uuid.UUID
    member_id: uuid.UUID
    role: Role
    display_name: str

    @property
    def is_staff(self) -> bool:
        return self.role != "student"

    @property
    def is_admin(self) -> bool:
        return self.role in ADMINS


def app_state(request: Request) -> AppState:
    return cast(AppState, request.app.state.ascend)


State = Annotated[AppState, Depends(app_state)]


def enter(db: Session, state: AppState, token: str) -> Identity | None:
    """Resolve a session token and set the transaction-local tenant context that row security reads."""
    row = db.execute(
        text("SELECT * FROM ascend.auth_enter(:token, :now, :idle)"),
        {
            "token": token_hash(token),
            "now": state.clock(),
            "idle": timedelta(days=state.settings.session_idle_days),
        },
    ).one_or_none()
    return None if row is None else Identity(**row._mapping)


def signed_in(request: Request, state: State) -> Iterator[Signed]:
    token = request.cookies.get(SESSION_COOKIE)
    if not token:
        raise ApiError("unauthenticated")
    with transaction(state.sessions) as db:
        identity = enter(db, state, token)
        if identity is None:
            raise ApiError("unauthenticated")
        yield Signed(db, state.clock(), state, token, identity)


SignedIn = Annotated[Signed, Depends(signed_in, scope="function")]


def member_context(signed: Signed, roles: tuple[Role, ...]) -> Ctx:
    who = signed.identity
    if who.tenant_id is None or who.membership_id is None or who.role is None:
        raise ApiError("membership_required")
    if who.must_change_password:
        raise ApiError("password_change_required")
    if roles and who.role not in roles:
        raise ApiError("forbidden")
    return Ctx(
        signed.db,
        signed.now,
        signed.app,
        who.user_id,
        who.tenant_id,
        who.membership_id,
        who.role,
        who.display_name,
    )


class Require:
    """Role gate used on every route: Require() admits any member, Require("teacher", ...) only those roles."""

    def __init__(self, *roles: Role) -> None:
        self.roles = roles

    def __call__(self, signed: SignedIn) -> Ctx:
        return member_context(signed, self.roles)


Member = Annotated[Ctx, Depends(Require())]
Student = Annotated[Ctx, Depends(Require("student"))]
Staff = Annotated[Ctx, Depends(Require(*STAFF))]
Admin = Annotated[Ctx, Depends(Require(*ADMINS))]
Owner = Annotated[Ctx, Depends(Require("owner"))]
