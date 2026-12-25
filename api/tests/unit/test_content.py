"""The synthetic curriculum: honest labels, citations that really contain the text, and fair answer keys."""

from __future__ import annotations

import random
import re

import pytest
from ascend_api.modules.assessment.grading import grade
from ascend_api.modules.assessment.schemas import ShortAnswer
from ascend_api.seed.content import load, papers
from ascend_api.seed.curriculum import _guide_pages
from ascend_api.seed.learner import right_answer, wrong_answer

CONCEPTS = [(seed, item) for seed in load() for item in seed.concepts()]
QUESTIONS = [(code, question) for seed in load() for _, code, question in seed.questions()]


def test_the_seven_fixed_subjects_exist_in_order() -> None:
    assert [seed.title_en for seed in load()] == [
        "Switching", "Processors", "Computer Services", "Databases", "Visual Basic", "Windows Systems",
        "Technical Reports",
    ]  # fmt: skip


@pytest.mark.parametrize("seed", load(), ids=lambda seed: seed.code)
def test_every_citation_points_at_a_page_that_contains_the_text(seed) -> None:
    pages = [body for _, body in _guide_pages(seed)]
    assert "محتوى تجريبي" in pages[0], "the first page says plainly that this is not a real syllabus"
    for index, concept in enumerate(seed.concepts()):
        first, second = pages[1 + 2 * index], pages[2 + 2 * index]
        assert concept.primary in first
        assert all(text in second for text in (concept.alternate, concept.analogy, concept.mnemonic))


@pytest.mark.parametrize(("code", "question"), QUESTIONS, ids=[code for code, _ in QUESTIONS])
def test_answer_keys_accept_the_right_answer_and_reject_a_slip(code: str, question) -> None:
    key = question.key()
    assert grade(key, right_answer(question)).result == "correct"
    for seed in range(4):
        assert grade(key, wrong_answer(question, random.Random(seed))).result != "correct", code


# Different learners phrase the same idea differently. Each is a fair answer that a rubric must not call wrong.
PARAPHRASES = {
    "sw-mac-table": [
        "عشان في الأول الجدول بيبقى فاضي ومش عارف الجهاز فين، وبعد ما الأجهزة ترد بيتعلم العناوين ويبعت للمنفذ الصح بس",
        "لأنه لسه ما يعرفش العنوان ده على أنهي منفذ، فبيعمل flooding. ولما يسجل عنوان المرسل في الجدول يبعت مباشر",
    ],
    "sw-vlan": ["كل VLAN نطاق بث لوحده، فالبث بتاع قسم مش بيوصل للقسم التاني حتى لو على نفس السويتش"],
    "db-foreign": ["لأن المفتاح الأجنبي لازم يشاور على صف موجود، ولو القسم مش موجود قاعدة البيانات هترفض الإضافة"],
}


@pytest.mark.parametrize(("concept", "text"), [(c, t) for c, texts in PARAPHRASES.items() for t in texts])
def test_fair_paraphrases_are_never_marked_wrong(concept: str, text: str) -> None:
    items = [item for _, item in CONCEPTS if item.code == concept]
    written = [question for item in items for question in item.question if question.kind == "short"]
    assert written
    results = [grade(question.key(), ShortAnswer(text=text)).result for question in written]
    assert "incorrect" not in results, results


def test_papers_are_built_only_from_the_question_bank() -> None:
    for seed in load():
        for paper in papers(seed):
            assert set(paper.questions) <= {code for code, _ in QUESTIONS}


def test_arabic_stays_arabic_and_latin_digits_are_used() -> None:
    for _, concept in CONCEPTS:
        for text in (concept.primary, concept.alternate, concept.analogy, concept.mnemonic, concept.summary):
            assert re.search(r"[\u0600-\u06ff]", text) and not re.search(r"[\u0660-\u0669]", text)
            assert "—" not in text and " · " not in text
