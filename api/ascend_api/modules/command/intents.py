"""Rule-based understanding of short requests in Egyptian Arabic and English.

Pure functions: text and a vocabulary in, a ranked list of typed intents out. Nothing here executes anything.
"""

from __future__ import annotations

import re
import uuid
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Annotated, Literal

from pydantic import Field

from ascend_api.core.http import DTO
from ascend_api.core.text import normalize, stem
from ascend_api.modules.identity.schemas import Palette
from ascend_api.modules.simulation.schemas import LabId

Page = Literal[
    "home",
    "study",
    "universe",
    "library",
    "labs",
    "memory",
    "exams",
    "planner",
    "cortex",
    "mistakes",
    "achievements",
    "room",
    "mindmap",
    "palace",
    "settings",
    "notes",
]
Mode = Literal["focus", "explore", "revision", "exam", "relaxed", "challenge"]


class OpenPage(DTO):
    kind: Literal["open"] = "open"
    page: Page
    subject_id: uuid.UUID | None = None
    lab_id: LabId | None = None


class Study(DTO):
    kind: Literal["study"] = "study"
    concept_id: uuid.UUID
    mode: Mode = "focus"


class MakeExam(DTO):
    kind: Literal["exam"] = "exam"
    subject_id: uuid.UUID
    question_count: int = Field(default=10, ge=3, le=30)
    minutes: int = Field(default=15, ge=5, le=180)
    focus: Literal["balanced", "weak", "adaptive"] = "balanced"


class BuildPlan(DTO):
    kind: Literal["plan"] = "plan"
    days: int = Field(default=7, ge=1, le=14)


class SetExamDate(DTO):
    kind: Literal["exam_date"] = "exam_date"
    subject_id: uuid.UUID
    exam_on: date


class SetAppearance(DTO):
    kind: Literal["appearance"] = "appearance"
    palette: Palette | None = None
    theme: Literal["dark", "light", "system"] | None = None


class WhatNext(DTO):
    kind: Literal["what_next"] = "what_next"


class HowAmI(DTO):
    kind: Literal["how_am_i"] = "how_am_i"
    subject_id: uuid.UUID | None = None


class EndSession(DTO):
    kind: Literal["end_session"] = "end_session"


Intent = Annotated[
    OpenPage | Study | MakeExam | BuildPlan | SetExamDate | SetAppearance | WhatNext | HowAmI | EndSession,
    Field(discriminator="kind"),
]
# These change stored data, so the person presses a confirmation before anything runs.
CONSEQUENTIAL = (Study, MakeExam, BuildPlan, SetExamDate, EndSession)


@dataclass(frozen=True, slots=True)
class Named:
    id: uuid.UUID
    names: tuple[str, ...]
    subject_id: uuid.UUID | None = None


@dataclass(frozen=True, slots=True)
class Vocabulary:
    subjects: Sequence[Named]
    concepts: Sequence[Named]
    today: date


@dataclass(frozen=True, slots=True)
class Match:
    intent: Intent
    score: float


def _words(*groups: str) -> frozenset[str]:
    return frozenset(stem(normalize(word)) for group in groups for word in group.split())


OPEN = _words("افتح افتحلي وريني ودي وديني روح اعرض هات خدني show open go take")
STUDY = _words("اشرح اشرحلي فهمني علمني ذاكر اذاكر ندرس ادرس ابدا نبدا learn study explain start teach")
EXAM = _words("امتحن امتحني امتحان اختبار اختبرني كويز quiz exam test")
PLAN = _words("رتب رتبلي نظم نظملي خطه خطط خططلي جدول جدولي plan schedule organise organize")
REVIEW = _words("راجع نراجع اراجع مراجعه مراجعات review revise revision")
WHAT = _words("ايه ايش شو what")
PLACE = _words("صفحه قسم page section")
TODAY = _words("اليوم النهارده today")
DO = _words("اعمل do next")
HOW = _words("مستوايا مستواي تقدمي ادائي نتيجتي عامل progress performance level doing")
END = _words("اقفل انهي الغي وقف end cancel close stop")
SESSION = _words("جلسه الجلسه session")
WEAK = _words("ضعيف ضعفي نقاط ضعف صعب weak weakest")
ADAPTIVE = _words("متدرج تكيفي adaptive")
DARK = _words("داكن غامق ليلي الليلي ضلمه مظلم dark night")
LIGHT = _words("فاتح نهاري النهاري منور light day")
SYSTEM = _words("تلقايي النظام system auto")
CHANGE = _words("غير خلي حول بدل فعل شغل change switch set use make turn")

PALETTES: dict[Palette, frozenset[str]] = {
    "serenity": _words("سكينه هدوء serenity soft"),
    "heritage": _words("تراث ملكي royal heritage"),
    "cocoa": _words("كاكاو cocoa"),
    "golden": _words("ذهبي ذهبيه golden gold"),
    "espresso": _words("اسبريسو espresso"),
    "ocean": _words("محيط بحر ocean sea"),
}
PAGES: tuple[tuple[Page, frozenset[str]], ...] = (
    ("labs", _words("معمل معامل محاكاه lab labs simulation simulator")),
    ("mistakes", _words("غلطاتي اخطايي غلطات اخطاء mistakes errors")),
    ("mindmap", _words("ذهنيه mindmap")),
    ("palace", _words("قصر palace")),
    ("room", _words("اوضه اوضتي غرفه غرفتي room")),
    ("library", _words("مكتبه ملفات كتب مذكره library files books materials")),
    ("notes", _words("ملاحظات ملاحظاتي notes")),
    ("universe", _words("خريطه المعرفه كون universe knowledge graph map")),
    ("memory", _words("ذاكره memory")),
    ("exams", _words("امتحانات اختبارات exams")),
    ("planner", _words("خطه خطتي جدول جدولي مواعيد مواعيدي plan planner schedule calendar")),
    ("achievements", _words("انجازاتي انجازات شارات achievements badges")),
    ("cortex", _words("كورتكس cortex توصيات recommendations")),
    ("settings", _words("اعدادات الاعدادات settings preferences")),
    ("study", _words("استوديو studio")),
    ("home", _words("الرييسيه رييسيه بيت home world عالم")),
)
LABS: tuple[tuple[LabId, frozenset[str]], ...] = (
    ("network", _words("شبكات شبكه سويتش سويتشات network switching vlan stp")),
    ("processor", _words("معالج معالجات بروسيسور processor cpu")),
    ("workshop", _words("صيانه هاردوير اعطال hardware repair")),
    ("database", _words("قواعد بيانات داتابيز database sql")),
    ("basic", _words("بيسك البرمجه basic visual vb")),
    ("system", _words("ويندوز تشغيل windows system")),
    ("report", _words("تقرير تقارير report reports")),
)
MODES: tuple[tuple[Mode, frozenset[str]], ...] = (
    ("challenge", _words("تحدي challenge")),
    ("relaxed", _words("هادي هدوء بالراحه relaxed calm")),
    ("explore", _words("استكشاف استكشف explore")),
)
MONTHS = {
    name: number
    for number, names in enumerate(
        (
            "يناير january jan",
            "فبراير february feb",
            "مارس march mar",
            "ابريل april apr",
            "مايو may",
            "يونيو june jun",
            "يوليو july jul",
            "اغسطس august aug",
            "سبتمبر september sep",
            "اكتوبر october oct",
            "نوفمبر november nov",
            "ديسمبر december dec",
        ),
        1,
    )
    for name in names.split()
}
WEEKDAYS = {
    normalize(name): number
    for number, names in enumerate(
        (
            "الاثنين الاتنين monday",
            "الثلاثاء التلات tuesday",
            "الاربعاء الاربع wednesday",
            "الخميس thursday",
            "الجمعة friday",
            "السبت saturday",
            "الاحد الحد sunday",
        )
    )
    for name in names.split()
}
# What students actually call the seven fixed subjects.
NICKNAMES: dict[str, tuple[str, ...]] = {
    "switching": ("سويتش", "سويتشات", "سويتشينج", "شبكات", "network"),
    "processors": ("بروسيسور", "معالج", "معالجات", "مايكروبروسيسور", "cpu"),
    "computer-services": ("صيانه", "هاردوير", "hardware", "maintenance"),
    "databases": ("داتابيز", "database", "sql"),
    "visual-basic": ("فيجوال", "فيجوال بيسك", "برمجه", "vb"),
    "windows-systems": ("ويندوز", "windows", "نظم تشغيل", "نظام تشغيل"),
    "technical-reports": ("تقرير", "تقارير", "ريبورت", "report"),
}
NUMBER = re.compile(r"\d+")
DAY_MONTH = re.compile(r"\b(\d{1,2})\s*[/.-]\s*(\d{1,2})(?:\s*[/.-]\s*(\d{4}))?\b")


def _safe_date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def find_date(text: str, today: date) -> date | None:
    """A day in the future, or None. A day and month already past this year mean next year."""
    plain = normalize(text)
    words = plain.split()
    if "بعد بكره" in plain or "day after tomorrow" in plain:
        return today + timedelta(days=2)
    if {"بكره", "غدا", "tomorrow"} & set(words):
        return today + timedelta(days=1)
    if found := DAY_MONTH.search(plain):
        day, month = int(found[1]), int(found[2])
        if found[3]:
            exact = _safe_date(int(found[3]), month, day)
            return exact if exact and exact > today else None
        return _next_occurrence(today, month, day)
    for index, word in enumerate(words):
        if month := MONTHS.get(word, 0):
            near = [int(item) for item in words[max(0, index - 1) : index + 2] if item.isdigit() and int(item) <= 31]
            if near:
                return _next_occurrence(today, month, near[0])
    if found := re.search(r"(?:بعد|in)\s+(\d+)\s*(?:يوم|ايام|days?)", plain):
        return today + timedelta(days=min(365, int(found[1])))
    if found := re.search(r"(?:بعد|in)\s+(\d+)\s*(?:اسبوع|اسابيع|weeks?)", plain):
        return today + timedelta(days=min(365, 7 * int(found[1])))
    if "بعد اسبوعين" in plain:
        return today + timedelta(days=14)
    if "بعد اسبوع" in plain or "next week" in plain:
        return today + timedelta(days=7)
    for word in words:
        if word in WEEKDAYS:
            return today + timedelta(days=(WEEKDAYS[word] - today.weekday() - 1) % 7 + 1)
    return None


def _next_occurrence(today: date, month: int, day: int) -> date | None:
    this_year = _safe_date(today.year, month, day)
    if this_year and this_year > today:
        return this_year
    return _safe_date(today.year + 1, month, day)


def find_minutes(text: str) -> int | None:
    plain = normalize(text)
    if found := re.search(r"(\d+)\s*(?:دقيقه|دقايق|دقيقة|د|minutes?|mins?)\b", plain):
        return int(found[1])
    if "ساعه ونص" in plain:
        return 90
    if "ساعتين" in plain or "two hours" in plain:
        return 120
    if "نص ساعه" in plain or "half an hour" in plain:
        return 30
    if "ربع ساعه" in plain:
        return 15
    if re.search(r"\b(?:ساعه|hour)\b", plain):
        return 60
    return None


def find_count(text: str) -> int | None:
    plain = normalize(text)
    found = re.search(r"(\d+)\s*(?:سوال|اسيله|سؤال|questions?)", plain)
    return int(found[1]) if found else None


def named_subject(subject_id: uuid.UUID, arabic: str, english: str, code: str) -> Named:
    return Named(subject_id, (arabic, english, code, *NICKNAMES.get(code, ())), subject_id)


def _parts(name: str) -> frozenset[str]:
    return frozenset(stem(part) for part in re.findall(r"[^\W_]+", normalize(name)) if len(part) > 1)


def best_named(words: Sequence[str], names: Sequence[Named], *, one_word: bool = False) -> tuple[Named, float] | None:
    """The entry whose name shares most with the request.

    One shared word out of several counts only when no other entry has it. one_word accepts such a word even in a
    long name, which suits the few subjects ("الشبكات") but not the many concepts.
    """
    asked = set(words)
    owners = Counter(part for item in names for part in {part for name in item.names for part in _parts(name)})
    best: tuple[Named, float] | None = None
    for item in names:
        for name in item.names:
            parts = _parts(name)
            shared = parts & asked
            if not shared:
                continue
            share = len(shared) / len(parts)
            if len(shared) == 1 and len(parts) > 1:
                word = next(iter(shared))
                if len(word) < 4 or owners[word] > 1 or (share < 0.5 and not one_word):
                    continue
            elif share < 0.5:
                continue
            score = share + 0.1 * len(shared)
            if best is None or score > best[1]:
                best = (item, score)
    return best


def interpret(text: str, vocabulary: Vocabulary, limit: int = 4) -> list[Match]:
    words = [stem(word) for word in re.findall(r"[^\W_]+", normalize(text))]
    asked = set(words)
    if not asked:
        return []
    found: list[Match] = []

    def add(score: float, intent: Intent) -> None:
        found.append(Match(intent, score))

    subject = best_named(words, vocabulary.subjects, one_word=True)
    concept = best_named(words, vocabulary.concepts)
    subject_id = subject[0].id if subject else (concept[0].subject_id if concept else None)
    when = find_date(text, vocabulary.today)
    mode = next((name for name, group in MODES if group & asked), None)

    if END & asked and SESSION & asked:
        add(3.0, EndSession())
    if when and subject and EXAM & asked:
        add(3.0, SetExamDate(subject_id=subject[0].id, exam_on=when))
    elif EXAM & asked and subject_id and not (OPEN & asked and PLACE & asked):
        count, minutes = find_count(text), find_minutes(text)
        questions = max(3, min(30, count or 10))
        focus: Literal["balanced", "weak", "adaptive"] = (
            "weak" if WEAK & asked else "adaptive" if ADAPTIVE & asked else "balanced"
        )
        time_limit = max(5, min(180, minutes or round(questions * 1.5)))
        add(2.6, MakeExam(subject_id=subject_id, question_count=questions, minutes=time_limit, focus=focus))
    if WHAT & asked and (STUDY & asked or REVIEW & asked or DO & asked):
        add(2.8, WhatNext())
    if HOW & asked:
        add(2.4, HowAmI(subject_id=subject[0].id if subject else None))
    if concept and (STUDY & asked or not (OPEN | EXAM | REVIEW | PLAN) & asked):
        bonus = 0.6 if STUDY & asked else 0.0
        add(1.4 + concept[1] + bonus, Study(concept_id=concept[0].id, mode=mode or "focus"))
    if PLAN & asked and not OPEN & asked:
        numbers = [int(item) for item in NUMBER.findall(normalize(text))]
        days = 1 if TODAY & asked else (numbers[0] if numbers else 7)
        add(2.5, BuildPlan(days=max(1, min(14, days))))
    theme: Literal["dark", "light", "system"] | None = (
        "dark" if DARK & asked else "light" if LIGHT & asked else "system" if SYSTEM & asked else None
    )
    palette = next((name for name, group in PALETTES.items() if group & asked), None)
    if (theme or palette) and (CHANGE & asked or len(asked) <= 3):
        add(2.3, SetAppearance(palette=palette, theme=theme))
    if REVIEW & asked and not WHAT & asked:
        add(2.0, OpenPage(page="memory", subject_id=subject[0].id if subject else None))
    for page, group in PAGES:
        if not group & asked:
            continue
        lab = next((name for name, names in LABS if names & asked), None) if page == "labs" else None
        score = 1.6 + (0.6 if OPEN & asked else 0) + (0.3 if lab else 0)
        add(score, OpenPage(page=page, subject_id=subject[0].id if subject else None, lab_id=lab))
    if subject and not found:
        add(1.2, OpenPage(page="universe", subject_id=subject[0].id))

    unique: dict[str, Match] = {}
    for match in sorted(found, key=lambda item: -item.score):
        unique.setdefault(match.intent.model_dump_json(), match)
    return list(unique.values())[:limit]
