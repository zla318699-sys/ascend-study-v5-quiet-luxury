"""Staff portals: what each role may do, and above all what it may not see."""

from __future__ import annotations

import uuid
from datetime import timedelta

import pytest
from conftest import Clock, Database, Person, School, World
from test_exams import begin, historical, save
from test_learning_flow import finish


class Staffed:
    """One institution: two teachers with one class each, two learners in different classes, one administrator."""

    def __init__(self, school: School, world: World) -> None:
        tenant = school.tenant_id
        self.school = school
        self.admin = world.person(tenant, "institution_admin", name="الإدارة")
        self.teacher, self.other_teacher = (world.person(tenant, "teacher", name=n) for n in ("هالة", "كريم"))
        self.learner, self.stranger = (world.person(tenant, name=n) for n in ("سلمى", "عمر"))
        self.group = self._class("شبكات أ", "switching", self.teacher, self.learner)
        self.other_group = self._class("قواعد ب", "databases", self.other_teacher, self.stranger)

    def _class(self, name: str, subject: str, teacher: Person, learner: Person) -> str:
        body = {
            "name": name,
            "term": "الأول",
            "subject_id": self.school.subject(subject),
            "teacher_id": str(teacher.member_id),
        }
        made = self.admin.post("/studio/classes", body)
        assert made.status_code == 201, made.text
        members = {"learner_ids": [str(learner.member_id)]}
        assert self.admin.put(f"/studio/classes/{made.json()['id']}/members", members).status_code == 200
        return made.json()["id"]


@pytest.fixture
def staffed(own_school: School, world: World) -> Staffed:
    return Staffed(own_school, world)


def test_a_teacher_sees_only_the_learners_of_their_own_classes(staffed: Staffed) -> None:
    finish(staffed.learner, staffed.school, staffed.school.concept("sw-frame"), right=False)
    finish(staffed.stranger, staffed.school, staffed.school.concept("sw-frame"), right=False)
    mine = [row["id"] for row in staffed.teacher.get("/studio/classes").json()["items"]]
    assert mine == [staffed.group]
    assert staffed.teacher.get(f"/studio/classes/{staffed.other_group}").status_code == 404
    report = staffed.teacher.get(f"/studio/learners/{staffed.learner.member_id}")
    assert report.status_code == 200 and report.json()["activity"]["attempts"] > 0
    assert staffed.teacher.get(f"/studio/learners/{staffed.stranger.member_id}").status_code == 404
    detail = staffed.teacher.get(f"/studio/classes/{staffed.group}").json()
    assert [row["name"] for row in detail["learners"]] == ["سلمى"]
    actions = [row["action"] for row in staffed.admin.get("/audit").json()["items"]]
    assert "learner.report_viewed" in actions, "opening a learner's report leaves a trace"


def test_private_notes_stay_private_from_every_role(staffed: Staffed) -> None:
    note = {"body": "سؤال محرج مش عايز حد يشوفه", "concept_id": staffed.school.concept("sw-frame")}
    assert staffed.learner.post("/notes", note).status_code == 201
    for person in (staffed.teacher, staffed.admin):
        assert person.get("/notes").status_code == 403
        found = person.get("/search", params={"q": "محرج"}).json()
        assert found["notes"] == []


def test_only_administrators_run_the_institution(staffed: Staffed) -> None:
    body = {"name": "x", "term": "y", "subject_id": staffed.school.subject("switching")}
    assert staffed.teacher.post("/studio/classes", body).status_code == 403
    assert staffed.teacher.get("/studio/report").status_code == 403
    known = {row["display_name"] for row in staffed.teacher.get("/members").json()["items"]}
    assert known == {"الإدارة", "هالة", "كريم", "سلمى"}, "colleagues and own learners, never another class"
    assert staffed.teacher.post("/members", {}).status_code == 403
    assert staffed.learner.get("/studio/classes").status_code == 403
    report = staffed.admin.get("/studio/report").json()
    assert report["classes"] == 2 and report["synthetic"] is True


def test_a_room_and_a_teacher_cannot_be_in_two_places(staffed: Staffed) -> None:
    slot = {"class_id": staffed.group, "weekday": 0, "start_minute": 540, "end_minute": 630, "room": "معمل 1"}
    assert staffed.admin.post("/studio/schedule", slot).status_code == 201
    clash = {**slot, "class_id": staffed.other_group, "start_minute": 600, "end_minute": 690}
    refused = staffed.admin.post("/studio/schedule", clash)
    assert refused.status_code == 409 and refused.json()["code"] == "schedule_conflict"
    assert staffed.admin.post("/studio/schedule", {**clash, "room": "معمل 2"}).status_code == 201


def test_an_assignment_is_done_only_by_work_after_it_was_published(staffed: Staffed, clock: Clock) -> None:
    concept = staffed.school.concept("sw-frame")
    finish(staffed.learner, staffed.school, concept)
    clock.advance(minutes=5)
    body = {
        "class_id": staffed.group,
        "title": "حل سؤالين",
        "kind": "concept",
        "concept_id": concept,
        "target": 2,
        "due_at": (clock.now + timedelta(days=2)).isoformat(),
        "publish": True,
    }
    made = staffed.teacher.post("/studio/assignments", body)
    assert made.status_code == 201, made.text
    mine = staffed.learner.get("/my/studies").json()["assignments"]
    assert [(item["title"], item["progress"], item["done"]) for item in mine] == [("حل سؤالين", 0, False)]
    assert staffed.stranger.get("/my/studies").json()["assignments"] == []
    clock.advance(minutes=5)
    finish(staffed.learner, staffed.school, concept)
    assert staffed.learner.get("/my/studies").json()["assignments"][0]["done"] is True
    work = staffed.teacher.get(f"/studio/assignments/{made.json()['id']}").json()["work"]
    assert [(row["name"], row["done"]) for row in work] == [("سلمى", True)]
    foreign = {**body, "class_id": staffed.other_group}
    assert staffed.teacher.post("/studio/assignments", foreign).status_code in {403, 404}


def class_exam(staffed: Staffed, clock: Clock) -> str:
    questions = [staffed.school.question(code) for code in ("sw-mac-table-q3", "sw-frame-q1")]
    draft = {
        "subject_id": staffed.school.subject("switching"),
        "title": "اختبار الفصل",
        "minutes": 20,
        "kind": "class",
        "question_ids": questions,
    }
    exam = staffed.teacher.post("/studio/exams", draft)
    assert exam.status_code == 201, exam.text
    given = {
        "class_id": staffed.group,
        "title": "الاختبار",
        "kind": "exam",
        "exam_id": exam.json()["id"],
        "due_at": (clock.now + timedelta(days=2)).isoformat(),
        "publish": True,
    }
    assert staffed.teacher.post("/studio/assignments", given).status_code == 201
    return exam.json()["id"]


def test_a_class_exam_is_invisible_until_assigned_and_allows_one_attempt(staffed: Staffed, clock: Clock) -> None:
    exam_id = class_exam(staffed, clock)
    assert staffed.stranger.post(f"/exams/{exam_id}/attempts").status_code == 404
    attempt = begin(staffed.learner, exam_id)
    staffed.learner.post(f"/exams/attempts/{attempt['id']}/submit")
    again = staffed.learner.post(f"/exams/{exam_id}/attempts")
    assert again.status_code == 409 and again.json()["code"] == "already_submitted"


def test_an_unclear_written_answer_waits_for_its_teacher(staffed: Staffed, clock: Clock) -> None:
    attempt = begin(staffed.learner, class_exam(staffed, clock))
    written = next(item for item in attempt["items"] if item["question"]["payload"]["kind"] == "short")
    vague = {"kind": "short", "text": "حاسس إن الموضوع له علاقة بحاجة اتشرحت قبل كده في الدرس وفيها مثال"}
    save(staffed.learner, attempt, written, vague)
    result = staffed.learner.post(f"/exams/attempts/{attempt['id']}/submit").json()
    assert result["waiting_for_review"] == 1 and result["status"] == "submitted"
    assert staffed.other_teacher.get("/studio/reviews").json()["items"] == []
    queue = staffed.teacher.get("/studio/reviews").json()["items"]
    assert len(queue) == 1 and queue[0]["learner_name"] == "سلمى" and queue[0]["model_answer"]
    grade = {"points": 1, "comment": "الفكرة موجودة بس ناقصة"}
    assert staffed.other_teacher.post(f"/studio/reviews/{queue[0]['answer_id']}", grade).status_code == 404
    assert staffed.teacher.post(f"/studio/reviews/{queue[0]['answer_id']}", {"points": 9}).status_code == 422
    assert staffed.teacher.post(f"/studio/reviews/{queue[0]['answer_id']}", grade).status_code == 204
    final = staffed.learner.get(f"/exams/attempts/{attempt['id']}/result").json()
    assert final["status"] == "graded" and final["earned"] == 1 and final["waiting_for_review"] == 0
    graded = next(item for item in final["items"] if item["question"]["id"] == written["question"]["id"])
    assert graded["feedback"]["note"] == "الفكرة موجودة بس ناقصة"


def test_staff_can_build_a_real_curriculum(staffed: Staffed) -> None:
    subject = staffed.school.subject("technical-reports")
    outline = staffed.teacher.post(
        f"/subjects/{subject}/chapters", {"title_ar": "كتابة الملخص", "title_en": "Writing abstracts"}
    ).json()
    chapter = outline["chapters"][-1]["id"]
    concept = {
        "chapter_id": chapter,
        "title_ar": "الملخص التنفيذي",
        "title_en": "Executive summary",
        "summary": "فقرة تقول للقارئ القرار وسببه.",
    }
    made = staffed.teacher.post("/concepts", concept)
    assert made.status_code == 201 and made.json()["synthetic"] is False
    first, second = made.json()["id"], staffed.school.concept("tr-structure")
    link = {"prerequisites": [{"concept_id": second, "reason": "لازم تعرف أجزاء التقرير الأول"}]}
    assert staffed.teacher.put(f"/concepts/{first}/links", link).status_code == 200
    circle = {"prerequisites": [{"concept_id": first, "reason": "لفة"}]}
    refused = staffed.teacher.put(f"/concepts/{second}/links", circle)
    assert refused.status_code == 422, "a circle of prerequisites would lock both concepts"
    text = {"variant": "primary", "body": "ابدأ بالقرار، وبعده السبب في جملة واحدة."}
    assert staffed.teacher.post(f"/concepts/{first}/explanations", text).status_code == 201
    question = {
        "concept_id": first,
        "prompt": "إيه أول حاجة تتكتب في الملخص التنفيذي؟",
        "payload": {"kind": "mcq", "options": [{"id": "a", "text": "القرار"}, {"id": "b", "text": "المراجع"}]},
        "solution": {"option_ids": ["a"]},
        "explanation": "القارئ محتاج القرار قبل التفاصيل.",
        "difficulty": 2,
        "status": "published",
    }
    assert staffed.teacher.post("/studio/questions", question).status_code == 201
    broken = {**question, "solution": {"option_ids": ["z"]}}
    assert staffed.teacher.post("/studio/questions", broken).status_code == 422, "an answer key that cannot be right"
    session = staffed.learner.post("/sessions", {"concept_id": first})
    assert session.status_code == 201
    assert staffed.learner.post("/concepts", concept).status_code == 403


def test_temporary_passwords_must_be_changed_before_anything_else(staffed: Staffed, world: World) -> None:
    body = {"identifier": f"new-{uuid.uuid4().hex[:8]}@synthetic.test", "display_name": "طالب جديد", "role": "student"}
    made = staffed.admin.post("/members", body)
    assert made.status_code == 201
    person = Person(
        world.make_client(),
        uuid.UUID(made.json()["member"]["membership_id"]),
        staffed.school.tenant_id,
        body["identifier"],
    )
    person.sign_in(made.json()["temporary_password"])
    blocked = person.get("/home")
    assert blocked.status_code == 403 and blocked.json()["code"] == "password_change_required"
    change = {"current_password": made.json()["temporary_password"], "new_password": "a-new-long-password"}
    assert person.post("/auth/password", change).status_code == 204
    person.sign_in("a-new-long-password")
    assert person.get("/home").status_code == 200


def test_uploads_are_checked_stored_privately_and_scoped(staffed: Staffed, database: Database) -> None:
    from io import BytesIO

    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, TextStringObject

    writer = PdfWriter()
    writer.add_blank_page(200, 200)
    buffer = BytesIO()
    writer.write(buffer)
    fields = {"subject_id": staffed.school.subject("switching"), "title": "ملزمة", "visibility": "staff"}
    good = {"file": ("m.pdf", buffer.getvalue(), "application/pdf")}
    made = staffed.teacher.request("POST", "/library", data=fields, files=good)
    assert made.status_code == 201, made.text
    document = made.json()["id"]
    assert staffed.learner.get(f"/library/{document}").status_code == 404
    file = staffed.teacher.get(f"/library/{document}/file")
    assert file.status_code == 200 and file.headers["content-disposition"].startswith("attachment")
    assert "sandbox" in file.headers["content-security-policy"] or file.headers["x-content-type-options"] == "nosniff"
    fake = {"file": ("m.pdf", b"<script>alert(1)</script>", "application/pdf")}
    assert staffed.teacher.request("POST", "/library", data=fields, files=fake).status_code == 422
    script = DictionaryObject({NameObject("/S"): NameObject("/JavaScript"), NameObject("/JS"): TextStringObject("1")})
    writer.root_object[NameObject("/OpenAction")] = writer._add_object(script)
    buffer = BytesIO()
    writer.write(buffer)
    active = {"file": ("m.pdf", buffer.getvalue(), "application/pdf")}
    refused = staffed.teacher.request("POST", "/library", data=fields, files=active)
    assert refused.status_code == 422 and refused.json()["details"][0]["code"] == "active_content"


def test_a_past_paper_is_not_an_exam_the_teacher_can_edit(staffed: Staffed) -> None:
    assert staffed.teacher.get("/exams").status_code == 200
    assert staffed.teacher.post(f"/exams/{historical(staffed.school)}/attempts").status_code == 403
