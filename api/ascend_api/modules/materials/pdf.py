"""PDF intake. Files are parsed, never executed: anything active, encrypted or oversized is refused."""

from __future__ import annotations

import io
from collections.abc import Iterable
from dataclasses import dataclass

from pypdf import PdfReader
from pypdf.errors import PyPdfError
from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, PdfObject

ACTIVE_KEYS = frozenset({"/JS", "/JavaScript", "/Launch", "/OpenAction", "/AA", "/EmbeddedFiles", "/RichMedia", "/XFA"})
ACTIVE_ACTIONS = frozenset({"/JavaScript", "/Launch", "/SubmitForm", "/ImportData", "/GoToE", "/Rendition"})
MAX_OBJECTS = 400_000


class Rejected(Exception):
    """code is shown to the user as a reason, for example active_content."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True, slots=True)
class Extracted:
    pages: tuple[str, ...]
    has_text: bool


def inspect(data: bytes, max_pages: int) -> Extracted:
    if not data.startswith(b"%PDF-"):
        raise Rejected("not_a_pdf")
    try:
        reader = PdfReader(io.BytesIO(data), strict=False)
        if reader.is_encrypted:
            raise Rejected("encrypted")
        if len(reader.pages) == 0 or len(reader.pages) > max_pages:
            raise Rejected("page_count")
        if _is_active(reader):
            raise Rejected("active_content")
        pages = tuple(_clean(page.extract_text() or "") for page in reader.pages)
    except Rejected:
        raise
    except (PyPdfError, ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError) as error:
        raise Rejected("unreadable") from error
    return Extracted(pages, any(len(page) > 20 for page in pages))


def _clean(text: str) -> str:
    return "".join(char for char in text if char in "\n\t" or char.isprintable()).strip()


def _is_active(reader: PdfReader) -> bool:
    """Walk every object, not only the catalog: active content can hide behind any indirect reference."""
    for number, obj in enumerate(_objects(reader)):
        if number > MAX_OBJECTS:
            raise Rejected("too_complex")
        if isinstance(obj, DictionaryObject):
            keys = set(obj.keys())
            # A document may name an opening page; only an action dictionary there is active.
            if "/OpenAction" in keys and not isinstance(_resolve(obj.raw_get("/OpenAction")), DictionaryObject):
                keys.discard("/OpenAction")
            if keys & ACTIVE_KEYS or obj.get("/S") in ACTIVE_ACTIONS:
                return True
    return False


def _resolve(obj: PdfObject | None) -> PdfObject | None:
    return obj.get_object() if isinstance(obj, IndirectObject) else obj


def _objects(reader: PdfReader) -> Iterable[PdfObject]:
    seen: set[tuple[int, int]] = set()
    stack: list[PdfObject | None] = [reader.trailer]
    while stack:
        obj = stack.pop()
        if isinstance(obj, IndirectObject):
            key = (obj.idnum, obj.generation)
            if key in seen:
                continue
            seen.add(key)
            obj = obj.get_object()
        if obj is None:
            continue
        yield obj
        if isinstance(obj, DictionaryObject):
            stack.extend(obj.raw_get(name) for name in obj)
        elif isinstance(obj, ArrayObject):
            stack.extend(list.__iter__(obj))
