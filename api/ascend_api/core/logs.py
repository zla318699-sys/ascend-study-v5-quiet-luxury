"""Log redaction: secrets are removed at any nesting depth before a record is formatted."""

from __future__ import annotations

import logging
import re
from collections.abc import Mapping
from typing import Any

SENSITIVE = re.compile(r"pass(word|wd)?|secret|token|cookie|authorization|csrf|dsn|answer|api[_-]?key", re.I)
INLINE = re.compile(
    r"(?i)\b(password|passwd|secret|token|cookie|authorization|csrf_token|x-csrf-token)\b(\s*[=:]\s*)(\"[^\"]*\"|'[^']*'|[^\s,;}\]]+)"
)
DSN = re.compile(r"(\w+(?:\+\w+)?://[^:/\s]+:)[^@\s]+@")
MASK = "[redacted]"


def redact(value: Any, depth: int = 0) -> Any:
    if depth > 8:
        return MASK
    if isinstance(value, Mapping):
        return {k: MASK if SENSITIVE.search(str(k)) else redact(v, depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        return [redact(item, depth + 1) for item in value]
    if isinstance(value, (bytes, bytearray)):
        return MASK
    if isinstance(value, str):
        return DSN.sub(rf"\1{MASK}@", INLINE.sub(rf"\1\2{MASK}", value))
    return value


class RedactingFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = redact(record.msg)
        if isinstance(record.args, Mapping):
            record.args = redact(record.args)
        elif record.args:
            record.args = tuple(redact(item) for item in record.args)
        return True


def configure_logging() -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    handler.addFilter(RedactingFilter())
    root = logging.getLogger("ascend")
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)
    root.propagate = False
