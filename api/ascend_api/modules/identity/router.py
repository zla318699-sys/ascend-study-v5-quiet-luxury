from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from ascend_api.core.context import SESSION_COOKIE, Admin, Owner, SignedIn, Staff, State, enter
from ascend_api.core.db import transaction
from ascend_api.core.guard import clear_cookies, client_address, set_cookie, start_csrf
from ascend_api.core.http import ApiError

from . import schemas, service

router = APIRouter()
Limit = Annotated[int, Query(ge=1, le=100)]
Cursor = Annotated[str | None, Query(max_length=512)]


@router.get("/auth/csrf", operation_id="getCsrf")
def get_csrf(request: Request, response: Response, state: State) -> schemas.Csrf:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        with transaction(state.sessions) as db:
            if enter(db, state, token) is None:
                token = None
                response.delete_cookie(
                    SESSION_COOKIE, path="/", secure=True, httponly=True, samesite="strict"
                )
    return schemas.Csrf(csrf_token=start_csrf(response, state, token))


@router.post("/auth/login", operation_id="login", status_code=204)
def login(body: schemas.Login, request: Request, response: Response, state: State) -> None:
    token = service.sign_in(state, body, client_address(request))
    set_cookie(response, SESSION_COOKIE, token, state.settings.session_absolute_days * 86400)
    start_csrf(response, state, token)


@router.get("/auth/session", operation_id="getSession")
def get_session(signed: SignedIn) -> schemas.SessionView:
    return service.session_view(signed)


@router.post("/auth/membership", operation_id="selectMembership", status_code=204)
def select_membership(body: schemas.MembershipSelection, response: Response, signed: SignedIn) -> None:
    token = service.select_membership(signed, body.membership_id)
    set_cookie(response, SESSION_COOKIE, token, signed.app.settings.session_absolute_days * 86400)
    start_csrf(response, signed.app, token)


@router.post("/auth/logout", operation_id="logout", status_code=204)
def logout(response: Response, signed: SignedIn) -> None:
    service.sign_out(signed)
    clear_cookies(response)


@router.post("/auth/password", operation_id="changePassword", status_code=204)
def change_password(body: schemas.PasswordChange, response: Response, signed: SignedIn) -> None:
    token = service.change_password(signed, body)
    set_cookie(response, SESSION_COOKIE, token, signed.app.settings.session_absolute_days * 86400)
    start_csrf(response, signed.app, token)


@router.get("/settings", operation_id="getSettings")
def get_settings(signed: SignedIn) -> schemas.UserSettings:
    return service.load_settings(signed.db, signed.identity.user_id)


@router.put("/settings", operation_id="updateSettings")
def update_settings(body: schemas.UserSettings, signed: SignedIn) -> schemas.UserSettings:
    return service.save_settings(signed.db, signed.identity.user_id, body, signed.now)


@router.get("/members", operation_id="listMembers")
def list_members(
    ctx: Staff, role: schemas.RoleName | None = None, cursor: Cursor = None, limit: Limit = 25
) -> schemas.MemberPage:
    return service.list_members(ctx, role, cursor, limit)


@router.post("/members", operation_id="addMember", status_code=201)
def add_member(body: schemas.MemberCreate, ctx: Admin) -> schemas.MemberCreated:
    return service.add_member(ctx, body)


@router.patch("/members/{membership_id}", operation_id="updateMember")
def update_member(membership_id: uuid.UUID, body: schemas.MemberUpdate, ctx: Admin) -> schemas.MemberView:
    if body.role is not None and ctx.role != "owner":
        raise ApiError("forbidden")
    return service.update_member(ctx, membership_id, body)


@router.get("/tenant", operation_id="getTenant")
def get_tenant(ctx: Admin) -> schemas.TenantView:
    return service.tenant(ctx)


@router.patch("/tenant", operation_id="updateTenant")
def update_tenant(body: schemas.TenantUpdate, ctx: Owner) -> schemas.TenantView:
    return service.rename_tenant(ctx, body)


@router.get("/audit", operation_id="listAudit")
def list_audit(ctx: Admin, cursor: Cursor = None, limit: Limit = 50) -> schemas.AuditPage:
    return service.audit_page(ctx, cursor, limit)
