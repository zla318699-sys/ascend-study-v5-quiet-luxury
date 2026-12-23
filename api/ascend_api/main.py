"""Composition root: the only place that knows every module."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import APIRouter, Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .core.config import Settings, get_settings
from .core.context import AppState, system_clock
from .core.db import assert_unprivileged, build_engine, build_sessions
from .core.guard import protect_writes
from .core.http import (
    API_HEADERS,
    Health,
    Problem,
    handle_http_error,
    handle_unexpected_error,
    handle_validation_error,
)
from .core.logs import configure_logging
from .core.static import WebApp
from .modules.identity.router import router as identity_router

PREFIX = "/api/v1"
ERRORS: dict[int | str, dict[str, object]] = {
    status: {"model": Problem, "description": text}
    for status, text in {
        401: "Not signed in",
        403: "Not allowed",
        404: "Not found, or not visible to the caller",
        409: "Conflict with the current state",
        422: "Invalid input",
        429: "Too many requests",
    }.items()
}


def build_api() -> APIRouter:
    api = APIRouter(prefix=PREFIX, dependencies=[Depends(protect_writes)], responses=ERRORS)

    @api.get("/health", operation_id="health", responses={})
    def health() -> Health:
        return Health(status="ok", api_version="v1")

    for router, tag in ((identity_router, "identity"),):
        api.include_router(router, tags=[tag])
    return api


def create_app(settings: Settings | None = None, clock: Callable[[], datetime] = system_clock) -> FastAPI:
    configure_logging()
    config = settings or get_settings()
    engine = build_engine(config)
    state = AppState(config, engine, build_sessions(engine), clock=clock)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        assert_unprivileged(engine)
        yield
        engine.dispose()

    app = FastAPI(
        title="ASCEND STUDY V5",
        version="1.0.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        redirect_slashes=False,
        lifespan=lifespan,
        generate_unique_id_function=lambda route: route.name,
    )
    app.state.ascend = state
    app.add_exception_handler(StarletteHTTPException, handle_http_error)
    app.add_exception_handler(RequestValidationError, handle_validation_error)
    app.add_exception_handler(Exception, handle_unexpected_error)

    @app.middleware("http")
    async def headers(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            for name, value in API_HEADERS.items():
                response.headers.setdefault(name, value)
        return response

    app.include_router(build_api())
    if config.web_dist.is_dir():
        app.mount("/", WebApp(config.web_dist), name="web")
    return app
