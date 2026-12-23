"""The command centre reads typed Egyptian Arabic, English and mixtures. Rules only: no model, no guessing."""

from __future__ import annotations

import uuid
from datetime import date

import pytest
from ascend_api.modules.command.intents import CONSEQUENTIAL, Named, Vocabulary, interpret, named_subject
from ascend_api.seed.content import load

TODAY = date(2026, 12, 21)  # a Monday
SUBJECTS = {seed.code: uuid.uuid5(uuid.NAMESPACE_OID, seed.code) for seed in load()}
CONCEPTS = {item.code: uuid.uuid5(uuid.NAMESPACE_OID, item.code) for seed in load() for item in seed.concepts()}
WORDS = Vocabulary(
    subjects=[named_subject(SUBJECTS[seed.code], seed.title_ar, seed.title_en, seed.code) for seed in load()],
    concepts=[
        Named(CONCEPTS[item.code], (item.title_ar, item.title_en), SUBJECTS[seed.code])
        for seed in load()
        for item in seed.concepts()
    ],
    today=TODAY,
)
NET, DB = SUBJECTS["switching"], SUBJECTS["databases"]


def first(text: str) -> dict:
    found = interpret(text, WORDS)
    assert found, f"nothing understood in: {text}"
    return found[0].intent.model_dump(exclude_none=True)


@pytest.mark.parametrize(
    ("text", "wanted"),
    [
        ("افتح المعامل", {"kind": "open", "page": "labs"}),
        ("وريني خطة النهارده", {"kind": "open", "page": "planner"}),
        ("وديني على الإعدادات", {"kind": "open", "page": "settings"}),
        ("open memory", {"kind": "open", "page": "memory"}),
        ("افتح معمل الشبكات", {"kind": "open", "page": "labs", "lab_id": "network"}),
        ("اشرحلي VLAN", {"kind": "study", "concept_id": CONCEPTS["sw-vlan"], "mode": "focus"}),
        ("فهّمني جدول عناوين MAC", {"kind": "study", "concept_id": CONCEPTS["sw-mac-table"], "mode": "focus"}),
        ("explain spanning tree", {"kind": "study", "concept_id": CONCEPTS["sw-stp"], "mode": "focus"}),
        ("ذاكر معايا دورة الجلب والتنفيذ", {"kind": "study", "concept_id": CONCEPTS["cpu-cycle"], "mode": "focus"}),
        ("إيه اللي أعمله دلوقتي؟", {"kind": "what_next"}),
        ("أعمل إيه النهارده", {"kind": "what_next"}),
        ("إيه مستوايا في قواعد البيانات؟", {"kind": "how_am_i", "subject_id": DB}),
        ("رتبلي خطة أسبوع", {"kind": "plan", "days": 7}),
        ("خطة ٣ أيام", {"kind": "plan", "days": 3}),
        ("خلي الشكل داكن", {"kind": "appearance", "theme": "dark"}),
        ("غيّر لثيم المحيط", {"kind": "appearance", "palette": "ocean"}),
        ("اقفل الجلسة", {"kind": "end_session"}),
    ],
)
def test_common_requests(text: str, wanted: dict) -> None:
    got = first(text)
    assert {key: got.get(key) for key in wanted} == wanted, got


@pytest.mark.parametrize(
    ("text", "count", "minutes"),
    [
        ("امتحني في الشبكات ٥ أسئلة", 5, None),
        ("امتحان شبكات 12 سؤال في 20 دقيقة", 12, 20),
        ("quiz me on switching 8 questions 15 minutes", 8, 15),
        ("اختبرني في السويتشات ربع ساعة", None, 15),
    ],
)
def test_exam_requests_keep_the_numbers(text: str, count: int | None, minutes: int | None) -> None:
    got = first(text)
    assert got["kind"] == "exam" and got["subject_id"] == NET
    assert count is None or got["question_count"] == count
    assert minutes is None or got["minutes"] == minutes


@pytest.mark.parametrize(
    ("text", "day"),
    [
        ("امتحان الشبكات يوم الأحد الجاي", date(2026, 12, 27)),
        ("امتحان الشبكات بكرة", date(2026, 12, 22)),
        ("امتحان الشبكات 15 يناير", date(2027, 1, 15)),
        ("switching exam on 15/1", date(2027, 1, 15)),
        ("امتحان الشبكات بعد 10 أيام", date(2026, 12, 31)),
    ],
)
def test_exam_dates_are_read_and_always_in_the_future(text: str, day: date) -> None:
    got = first(text)
    assert got["kind"] == "exam_date" and got["exam_on"] == day and got["subject_id"] == NET


@pytest.mark.parametrize("text", ["", "؟؟؟", "صباح الخير", "asdkjh qwe", "١٢٣", "؛ DROP TABLE users", "بحبك"])
def test_the_command_centre_says_it_did_not_understand(text: str) -> None:
    assert interpret(text, WORDS) == []


def test_everything_that_writes_data_needs_a_confirmation() -> None:
    writes = {"study", "exam", "plan", "exam_date", "end_session"}
    assert {item.model_fields["kind"].default for item in CONSEQUENTIAL} == writes


def test_a_subject_name_alone_opens_it_and_starts_nothing() -> None:
    for text in ("الشبكات", "داتابيز", "ويندوز", "التقارير"):
        found = interpret(text, WORDS)
        assert found[0].intent.kind == "open" and not [m for m in found if isinstance(m.intent, CONSEQUENTIAL)], text
