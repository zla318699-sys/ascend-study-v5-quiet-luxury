"""One error envelope and one set of response headers for the whole API."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Literal

from fastapi import Request
from fastapi.exceptions import HTTPException, RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException as StarletteHTTPException

API_HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Vary": "Accept-Language",
}


class DTO(BaseModel):
    """Every request and response body: unknown fields are rejected and inputs never appear in errors."""

    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)


class Health(DTO):
    status: Literal["ok"]
    api_version: Literal["v1"]


class Issue(DTO):
    field: str
    code: str


class Problem(DTO):
    code: str
    message: str
    details: list[Issue]


# code: (status, Arabic, English)
PROBLEMS: Mapping[str, tuple[int, str, str]] = {
    "bad_request": (400, "تعذّر تنفيذ الطلب.", "Invalid request."),
    "unauthenticated": (401, "سجّل الدخول للمتابعة.", "Sign in to continue."),
    "invalid_credentials": (401, "بيانات الدخول غير صحيحة.", "The sign-in details are not correct."),
    "membership_required": (403, "اختر المساحة التي تريد العمل فيها.", "Choose a workspace first."),
    "password_change_required": (
        403,
        "غيّر كلمة المرور المؤقتة أولًا.",
        "Change the temporary password first.",
    ),
    "forbidden": (403, "ليس لديك إذن بهذا الإجراء.", "Permission denied."),
    "csrf_failed": (403, "انتهت صلاحية الصفحة. حدّثها وأعد المحاولة.", "The page expired. Refresh and retry."),
    "not_found": (404, "العنصر المطلوب غير موجود.", "Resource not found."),
    "method_not_allowed": (405, "طريقة الطلب غير متاحة.", "Method not allowed."),
    "conflict": (409, "تغيّرت البيانات. حدّثها وأعد المحاولة.", "Refresh and retry."),
    "attempt_required": (
        409,
        "أجب أولًا، ثم تظهر الإجابة النموذجية.",
        "Answer first; the solution appears after.",
    ),
    "step_mismatch": (409, "انتقلت الجلسة إلى خطوة أخرى.", "The session has moved to another step."),
    "exam_in_progress": (409, "أنهِ الامتحان الجاري أولًا.", "Finish the running exam first."),
    "exam_closed": (409, "انتهى وقت الامتحان وتم تسليمه.", "The exam time is over and it was submitted."),
    "already_submitted": (409, "سلّمت هذا الامتحان من قبل.", "You have already handed in this exam."),
    "not_enough_questions": (
        409,
        "لا توجد أسئلة كافية لهذا الاختيار. وسّع النطاق أو قلّل العدد.",
        "There are not enough questions for this choice. Widen the scope or ask for fewer.",
    ),
    "confirmation_required": (409, "أكّد الإجراء قبل تنفيذه.", "Confirm the action before it runs."),
    "schedule_conflict": (409, "يتعارض الموعد مع موعد آخر.", "This time overlaps another slot."),
    "file_rejected": (422, "الملف غير صالح أو يحتوي على عناصر غير آمنة.", "The file is invalid or unsafe."),
    "file_too_large": (413, "حجم الملف أكبر من المسموح.", "The file is larger than allowed."),
    "invalid_request": (422, "راجع البيانات المدخلة.", "Check your input."),
    "weak_password": (
        422,
        "استخدم كلمة مرور من ١٢ حرفًا على الأقل.",
        "Use a password of 12 characters or more.",
    ),
    "query_rejected": (422, "تعذّر تنفيذ الاستعلام داخل المعمل.", "The sandbox could not run this query."),
    "rate_limited": (429, "انتظر قليلًا ثم أعد المحاولة.", "Try again later."),
    "internal_error": (500, "تعذّر إتمام الطلب.", "Request failed."),
}
BY_STATUS = {
    400: "bad_request",
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "file_too_large",
    422: "invalid_request",
    429: "rate_limited",
}


class ApiError(HTTPException):
    """Raise by code. The client sees the localized message and never an internal detail."""

    def __init__(self, code: str, *, details: Sequence[Issue] = (), headers: Mapping[str, str] | None = None) -> None:
        super().__init__(PROBLEMS[code][0], code, dict(headers) if headers else None)
        self.code = code
        self.issues = list(details)


def refusal(field: str, code: str) -> ApiError:
    """A well-formed request that cannot be accepted, naming the field so that a form can point at it."""
    return ApiError("invalid_request", details=[Issue(field=field, code=code)])


def prefers_english(request: Request) -> bool:
    return request.headers.get("accept-language", "").strip().lower().startswith("en")


def problem_response(
    request: Request, code: str, *, details: Sequence[Issue] = (), headers: Mapping[str, str] | None = None
) -> JSONResponse:
    status, arabic, english = PROBLEMS[code]
    message = english if prefers_english(request) else arabic
    allowed = {key: value for key, value in (headers or {}).items() if key.lower() in {"allow", "retry-after"}}
    body = Problem(code=code, message=message, details=list(details)).model_dump()
    return JSONResponse(body, status, {**API_HEADERS, **allowed})


async def handle_http_error(request: Request, error: Exception) -> JSONResponse:
    if isinstance(error, ApiError):
        return problem_response(request, error.code, details=error.issues, headers=error.headers)
    assert isinstance(error, StarletteHTTPException)
    return problem_response(request, BY_STATUS.get(error.status_code, "bad_request"), headers=error.headers)


async def handle_validation_error(request: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)
    issues = [
        Issue(field=".".join(str(part) for part in item["loc"][1:]) or "body", code=str(item["type"]))
        for item in error.errors()[:20]
    ]
    return problem_response(request, "invalid_request", details=issues)


async def handle_unexpected_error(request: Request, _error: Exception) -> JSONResponse:
    return problem_response(request, "internal_error")
