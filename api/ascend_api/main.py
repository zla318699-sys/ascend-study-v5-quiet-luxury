"""Composition root: the only place that knows every module."""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from .core.config import Settings, get_settings
from .core.context import AppState, system_clock
from .core.db import assert_unprivileged, build_engine, build_sessions
from .core.events import (
    ConceptCompleted,
    EventBus,
    EvidenceRecorded,
    ExamAnswerGraded,
    ExamGraded,
    LabCompleted,
    MasteryChanged,
)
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
from .modules.academic.router import router as academic_router
from .modules.assessment.router import router as assessment_router
from .modules.command.router import router as command_router
from .modules.cortex.router import router as cortex_router
from .modules.home.router import router as home_router
from .modules.identity.router import router as identity_router
from .modules.learning import service as learning
from .modules.learning.router import router as learning_router
from .modules.materials.router import router as materials_router
from .modules.memory import service as memory
from .modules.memory.router import router as memory_router
from .modules.planner import service as planner
from .modules.planner.router import router as planner_router
from .modules.simulation.router import router as simulation_router
from .modules.studio.router import router as studio_router

TITLE, VERSION = "ASCEND STUDY V5", "1.0.0"
PREFIX = "/api/v1"
ROUTERS = {
    "identity": identity_router,
    "materials": materials_router,
    "academic": academic_router,
    "assessment": assessment_router,
    "learning": learning_router,
    "memory": memory_router,
    "planner": planner_router,
    "simulation": simulation_router,
    "cortex": cortex_router,
    "studio": studio_router,
    "home": home_router,
    "command": command_router,
}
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

    for tag, router in ROUTERS.items():
        api.include_router(router, tags=[tag])
    return api


def build_bus() -> EventBus:
    """Handlers run in this order inside the publisher's transaction: evidence first, then what depends on it."""
    bus = EventBus()
    bus.subscribe(ExamAnswerGraded, learning.on_exam_answer)
    bus.subscribe(EvidenceRecorded, learning.on_evidence)
    bus.subscribe(EvidenceRecorded, memory.on_evidence)
    bus.subscribe(EvidenceRecorded, planner.on_evidence)
    bus.subscribe(ConceptCompleted, memory.on_completed)
    bus.subscribe(ConceptCompleted, planner.on_completed)
    bus.subscribe(MasteryChanged, planner.on_mastery)
    bus.subscribe(ExamGraded, planner.on_exam)
    bus.subscribe(LabCompleted, planner.on_lab)
    return bus


def contract() -> dict[str, Any]:
    """The OpenAPI document, built without a database or any setting."""
    app = FastAPI(title=TITLE, version=VERSION, generate_unique_id_function=lambda route: route.name)
    app.include_router(build_api())
    return app.openapi()


def create_app(settings: Settings | None = None, clock: Callable[[], datetime] = system_clock) -> FastAPI:
    configure_logging()
    config = settings or get_settings()
    engine = build_engine(config)
    state = AppState(config, engine, build_sessions(engine), bus=build_bus(), clock=clock)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        assert_unprivileged(engine)
        yield
        engine.dispose()

    app = FastAPI(
        title=TITLE,
        version=VERSION,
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
