"""Cross-site request protection, cookies and shared rate limits."""

from __future__ import annotations

from datetime import timedelta

from fastapi import Request, Response
from sqlalchemy import text

from .context import SESSION_COOKIE, AppState, State, app_state
from .db import transaction
from .http import ApiError
from .security import issue_csrf, keyed_hash, verify_csrf

CSRF_COOKIE = "__Host-ascend-v5-csrf"
CSRF_HEADER = "X-CSRF-Token"
SAFE = frozenset({"GET", "HEAD", "OPTIONS"})


def set_cookie(response: Response, name: str, value: str, max_age: int) -> None:
    # __Host- requires Secure, Path=/ and no Domain. Browsers accept Secure cookies on localhost.
    response.set_cookie(name, value, max_age=max_age, path="/", secure=True, httponly=True, samesite="strict")


def clear_cookies(response: Response) -> None:
    for name in (SESSION_COOKIE, CSRF_COOKIE):
        response.delete_cookie(name, path="/", secure=True, httponly=True, samesite="strict")


def start_csrf(response: Response, state: AppState, session_token: str | None) -> str:
    token = issue_csrf(state.settings.key, session_token)
    set_cookie(response, CSRF_COOKIE, token, state.settings.session_absolute_days * 86400)
    return token


def protect_writes(request: Request, state: State) -> None:
    """Every state-changing request needs an allowed Origin and a token bound to the current session."""
    if request.method in SAFE:
        return
    if request.headers.get("origin") not in state.settings.allowed_origins:
        raise ApiError("csrf_failed")
    if request.headers.get("sec-fetch-site", "same-origin") not in {"same-origin", "none"}:
        raise ApiError("csrf_failed")
    header, cookie = request.headers.get(CSRF_HEADER, ""), request.cookies.get(CSRF_COOKIE, "")
    if not header or header != cookie:
        raise ApiError("csrf_failed")
    if not verify_csrf(state.settings.key, header, request.cookies.get(SESSION_COOKIE)):
        raise ApiError("csrf_failed")


def client_address(request: Request) -> str:
    # X-Forwarded-For is deliberately ignored: without a configured proxy it is attacker-controlled.
    return request.client.host if request.client else "unknown"


def rate_limit(state: AppState, scope: str, subject: str, *, limit: int, window: timedelta) -> None:
    """Counts in its own transaction, so a rejected or failed request still counts."""
    with transaction(state.sessions) as db:
        row = db.execute(
            text("SELECT * FROM ascend.rate_hit(:key, :now, :window, :limit)"),
            {
                "key": keyed_hash(state.settings.key, "rate", scope, subject),
                "now": state.clock(),
                "window": window,
                "limit": limit,
            },
        ).one()
    if not row.allowed:
        raise ApiError("rate_limited", headers={"Retry-After": str(row.retry_after)})


class Throttle:
    """Per-session limit for expensive routes such as uploads, SQL grading and command interpretation."""

    def __init__(self, scope: str, limit: int, seconds: int) -> None:
        self.scope, self.limit, self.window = scope, limit, timedelta(seconds=seconds)

    def __call__(self, request: Request) -> None:
        subject = request.cookies.get(SESSION_COOKIE) or client_address(request)
        rate_limit(app_state(request), self.scope, subject, limit=self.limit, window=self.window)
