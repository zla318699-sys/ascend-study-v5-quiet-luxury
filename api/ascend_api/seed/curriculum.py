"""Writes the synthetic curriculum into one tenant: subjects, concepts, cited pages, questions and papers.

Runs with the operator (maintenance) role. The study guide is generated from the same text the app teaches, so a
citation always points at a page that really contains the sentence.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime

from sqlalchemy.orm import Session

from ascend_api.core.text import search_text
from ascend_api.modules.academic.models import Chapter, Concept, ConceptEdge, Explanation, Subject
from ascend_api.modules.assessment.models import Exam, ExamQuestion, Question, QuestionSolution
from ascend_api.modules.materials.models import Document, DocumentPage

from .content import Paper, SeedConcept, SeedQuestion, SeedSubject, load, papers

PER_PAGE = 4
DISCLAIMER = "محتوى تجريبي مكتوب لاختبار المنصة. مش من المنهج الرسمي، ومش امتحان حقيقي."


@dataclass
class Curriculum:
    """Ids by code, so the demo can point at what was just written."""

    subjects: dict[str, uuid.UUID] = field(default_factory=dict)
    concepts: dict[str, uuid.UUID] = field(default_factory=dict)
    questions: dict[str, uuid.UUID] = field(default_factory=dict)
    exams: dict[tuple[str, str, int | None], uuid.UUID] = field(default_factory=dict)
    keys: dict[uuid.UUID, SeedQuestion] = field(default_factory=dict)


@dataclass
class Writer:
    db: Session
    tenant_id: uuid.UUID
    now: datetime
    made: Curriculum = field(default_factory=Curriculum)

    def add_document(
        self,
        subject_id: uuid.UUID,
        kind: str,
        title: str,
        pages: Iterable[tuple[str, str]],
        *,
        year: int | None = None,
        paired: uuid.UUID | None = None,
    ) -> uuid.UUID:
        bodies = list(pages)
        document = Document(
            tenant_id=self.tenant_id,
            id=uuid.uuid4(),
            subject_id=subject_id,
            kind=kind,
            title=title,
            year=year,
            origin="synthetic",
            visibility="everyone",
            paired_document_id=paired,
            page_count=len(bodies),
            extraction="written",
            updated_at=self.now,
        )
        self.db.add(document)
        self.db.flush()
        self.db.add_all(
            DocumentPage(
                tenant_id=self.tenant_id,
                id=uuid.uuid4(),
                document_id=document.id,
                page_number=number,
                section=section,
                body=body,
                search_text=search_text(f"{section} {body}"),
            )
            for number, (section, body) in enumerate(bodies, 1)
        )
        return document.id

    def subject(self, order: int, seed: SeedSubject) -> None:
        subject_id = self.made.subjects[seed.code] = uuid.uuid4()
        self.db.add(
            Subject(
                tenant_id=self.tenant_id,
                id=subject_id,
                code=seed.code,
                title_ar=seed.title_ar,
                title_en=seed.title_en,
                summary_ar=seed.summary,
                sort_order=order,
                lab_id=seed.lab,
            )
        )
        self.db.flush()
        guide = self.add_document(
            subject_id, "study_guide", f"دليل المذاكرة التجريبي: {seed.title_ar}", _guide_pages(seed)
        )
        page = 2  # page 1 is the cover
        for chapter_order, chapter in enumerate(seed.chapter):
            chapter_id = uuid.uuid4()
            self.db.add(
                Chapter(
                    tenant_id=self.tenant_id,
                    id=chapter_id,
                    subject_id=subject_id,
                    title_ar=chapter.title_ar,
                    title_en=chapter.title_en,
                    sort_order=chapter_order,
                )
            )
            self.db.flush()
            for concept in chapter.concept:
                self.concept(subject_id, chapter_id, guide, page, concept)
                page += 2
        self.db.flush()
        self.papers(subject_id, seed)

    def concept(
        self, subject_id: uuid.UUID, chapter_id: uuid.UUID, guide: uuid.UUID, page: int, seed: SeedConcept
    ) -> None:
        concept_id = self.made.concepts[seed.code] = uuid.uuid4()
        lab_id, _, scenario = seed.lab.partition("/")
        self.db.add(
            Concept(
                tenant_id=self.tenant_id,
                id=concept_id,
                subject_id=subject_id,
                chapter_id=chapter_id,
                code=seed.code,
                title_ar=seed.title_ar,
                title_en=seed.title_en,
                summary_ar=seed.summary,
                difficulty=seed.difficulty,
                importance=seed.importance,
                minutes=seed.minutes,
                sort_order=len(self.made.concepts),
                lab_id=lab_id or None,
                lab_scenario=scenario or None,
                visual=seed.visual.model_dump(mode="json", exclude_none=True) if seed.visual else None,
                synthetic=True,
            )
        )
        self.db.flush()
        for variant, body, at in (
            ("primary", seed.primary, page),
            ("alternate", seed.alternate, page + 1),
            ("analogy", seed.analogy, page + 1),
            ("mnemonic", seed.mnemonic, page + 1),
        ):
            self.db.add(
                Explanation(
                    tenant_id=self.tenant_id,
                    id=uuid.uuid4(),
                    concept_id=concept_id,
                    variant=variant,
                    body=body,
                    document_id=guide,
                    page_number=at,
                    synthetic=True,
                )
            )
        for number, question in enumerate(seed.question, 1):
            self.question(subject_id, concept_id, f"{seed.code}-q{number}", question, guide, page)

    def question(
        self,
        subject_id: uuid.UUID,
        concept_id: uuid.UUID,
        code: str,
        seed: SeedQuestion,
        guide: uuid.UUID,
        page: int,
    ) -> None:
        question_id = self.made.questions[code] = uuid.uuid4()
        self.made.keys[question_id] = seed
        key = seed.key()
        self.db.add(
            Question(
                tenant_id=self.tenant_id,
                id=question_id,
                subject_id=subject_id,
                concept_id=concept_id,
                code=code,
                kind=seed.kind,
                prompt=seed.prompt,
                payload=key.payload.model_dump(mode="json"),
                hint=seed.hint,
                difficulty=seed.difficulty,
                expected_seconds=seed.seconds,
                purpose="both",
                status="published",
                document_id=guide,
                page_number=page,
                synthetic=True,
                updated_at=self.now,
            )
        )
        self.db.flush()
        self.db.add(
            QuestionSolution(
                tenant_id=self.tenant_id,
                id=question_id,
                answer=key.solution.model_dump(mode="json", exclude_none=True),
                explanation=seed.why,
                rubric=[idea.model_dump(mode="json") for idea in key.rubric],
                error_tags=key.error_tags,
            )
        )

    def papers(self, subject_id: uuid.UUID, seed: SeedSubject) -> None:
        by_code = {code: question for _, code, question in seed.questions()}
        for paper in papers(seed):
            chosen = [(code, by_code[code]) for code in paper.questions]
            name = f"امتحان تجريبي {paper.year}" if paper.year else "امتحان تدريبي"
            document_id = None
            if paper.kind == "historical":
                document_id = self.add_document(
                    subject_id, "exam", f"{name}: {seed.title_ar}", _paper_pages(name, chosen), year=paper.year
                )
                self.add_document(
                    subject_id,
                    "exam_solution",
                    f"حل {name}: {seed.title_ar}",
                    _solution_pages(name, chosen),
                    year=paper.year,
                    paired=document_id,
                )
            self.exam(subject_id, seed, paper, f"{name}: {seed.title_ar}", document_id, chosen)

    def exam(
        self,
        subject_id: uuid.UUID,
        seed: SeedSubject,
        paper: Paper,
        title: str,
        document_id: uuid.UUID | None,
        chosen: list[tuple[str, SeedQuestion]],
    ) -> None:
        exam_id = self.made.exams[seed.code, paper.kind, paper.year] = uuid.uuid4()
        seconds = sum(question.seconds for _, question in chosen)
        self.db.add(
            Exam(
                tenant_id=self.tenant_id,
                id=exam_id,
                subject_id=subject_id,
                title=title,
                kind=paper.kind,
                minutes=max(10, 5 * round(seconds * 1.4 / 300)),
                status="published",
                year=paper.year,
                document_id=document_id,
                question_count=len(chosen),
                total_points=sum(question.difficulty for _, question in chosen),
                synthetic=True,
            )
        )
        self.db.flush()
        self.db.add_all(
            ExamQuestion(
                tenant_id=self.tenant_id,
                id=uuid.uuid4(),
                exam_id=exam_id,
                question_id=self.made.questions[code],
                position=position,
                points=question.difficulty,
            )
            for position, (code, question) in enumerate(chosen, 1)
        )

    def edges(self, subjects: Iterable[SeedSubject]) -> None:
        for subject in subjects:
            for concept in subject.concepts():
                for kind, links in (("prerequisite", concept.needs), ("related", concept.related)):
                    for link in links:
                        self.db.add(
                            ConceptEdge(
                                tenant_id=self.tenant_id,
                                id=uuid.uuid4(),
                                from_id=self.made.concepts[link.code],
                                to_id=self.made.concepts[concept.code],
                                kind=kind,
                                reason_ar=link.why,
                            )
                        )


def _guide_pages(seed: SeedSubject) -> Iterable[tuple[str, str]]:
    yield "الغلاف", f"{seed.title_ar}\n{seed.summary}\n\n{DISCLAIMER}"
    for concept in seed.concepts():
        yield concept.title_ar, concept.primary
        yield (
            f"{concept.title_ar}: بطريقة تانية",
            f"{concept.alternate}\n\nتشبيه\n{concept.analogy}\n\nجملة للحفظ\n{concept.mnemonic}",
        )


def _paper_pages(name: str, chosen: list[tuple[str, SeedQuestion]]) -> Iterable[tuple[str, str]]:
    yield "تعليمات", f"{name}\n\n{DISCLAIMER}\n\nجاوب على كل الأسئلة. الدرجة مكتوبة جنب كل سؤال."
    for start in range(0, len(chosen), PER_PAGE):
        part = chosen[start : start + PER_PAGE]
        body = "\n\n".join(
            f"سؤال {number} ({question.difficulty} درجات)\n{question.printed()}"
            for number, (_, question) in enumerate(part, start + 1)
        )
        yield f"الأسئلة {start + 1} إلى {start + len(part)}", body


def _solution_pages(name: str, chosen: list[tuple[str, SeedQuestion]]) -> Iterable[tuple[str, str]]:
    yield "عن الحل", f"حل {name}\n\n{DISCLAIMER}\n\nالحل بيفتح بعد ما تسلّم الامتحان."
    for start in range(0, len(chosen), PER_PAGE):
        part = chosen[start : start + PER_PAGE]
        body = "\n\n".join(
            f"سؤال {number}\nالإجابة:\n{question.printed_answer()}\nليه؟ {question.why}"
            for number, (_, question) in enumerate(part, start + 1)
        )
        yield f"حل الأسئلة {start + 1} إلى {start + len(part)}", body


def write_curriculum(db: Session, tenant_id: uuid.UUID, now: datetime) -> Curriculum:
    writer = Writer(db, tenant_id, now)
    subjects = load()
    for order, seed in enumerate(subjects):
        writer.subject(order, seed)
    writer.edges(subjects)
    db.flush()
    return writer.made
