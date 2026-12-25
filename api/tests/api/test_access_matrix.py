"""Every route in the contract is attacked: without a session, with the wrong role and from another institution.

The list comes from the application itself, so a new route is covered the moment it exists.
"""

from __future__ import annotations

import re
import uuid

import pytest
from ascend_api.main import contract
from conftest import Clock, Database, Person, School, World
from test_learning_flow import finish
from test_studio_access import Staffed, class_exam

OPEN = {"health", "getCsrf", "login"}
SIGNED_IN_ONLY = {"getSession", "logout", "selectMembership", "changePassword"}
OPERATIONS = [
    (operation["operationId"], method.upper(), path.removeprefix("/api/v1"))
    for path, methods in contract()["paths"].items()
    for method, operation in methods.items()
]
STUDENT_ONLY = {
    "getCortex", "getMemory", "getPlan", "getMissions", "getUniverse", "listLabs", "listMistakes", "listNotes",
    "listSessions", "getCurrentSession", "getAvailability", "listAchievements", "getPalace", "getMyStudies",
    "listExamAttempts", "listExamDates", "listCortexDecisions", "getNextQuestion",
}  # fmt: skip
STAFF = {name for name, _, path in OPERATIONS if path.startswith("/studio")} | {
    "addConcept", "updateConcept", "replaceConceptLinks", "addChapter", "updateChapter", "addExplanation",
    "updateExplanation", "deleteExplanation", "listMembers", "addMember", "updateMember", "getTenant", "updateTenant",
    "listAudit",
}  # fmt: skip


Owned = tuple[Staffed, dict[str, str]]


def filled(path: str) -> str:
    return re.sub(r"\{page_number\}", "1", re.sub(r"\{(?!page_number)\w+\}", str(uuid.uuid4()), path))


@pytest.mark.parametrize(("name", "method", "path"), [op for op in OPERATIONS if op[0] not in OPEN])
def test_nothing_works_without_a_session(world: World, name: str, method: str, path: str) -> None:
    person = Person(world.make_client(), uuid.uuid4(), uuid.uuid4(), "nobody")
    person.refresh()
    response = person.request(method, filled(path), json={})
    assert response.status_code == 401, f"{name}: {response.status_code} {response.text[:200]}"


def test_writes_need_the_csrf_token_and_the_right_origin(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    for name, method, path in OPERATIONS:
        if method == "GET":
            continue
        forged = person.client.request(
            method,
            f"/api/v1{filled(path)}",
            json={},
            headers={"Origin": "https://evil.test", "X-CSRF-Token": person.csrf},
        )
        assert forged.status_code == 403 and forged.json()["code"] == "csrf_failed", name
        bare = person.client.request(
            method, f"/api/v1{filled(path)}", json={}, headers={"Origin": "https://study.test"}
        )
        assert bare.status_code == 403, name


def test_roles_are_checked_before_anything_else(school: School, world: World) -> None:
    student = world.person(school.tenant_id)
    teacher = world.person(school.tenant_id, "teacher")
    for name, method, path in OPERATIONS:
        if name in STAFF:
            got = student.request(method, filled(path), json={}).status_code
            assert got == 403, f"student {name}: {got}"
        if name in STUDENT_ONLY:
            got = teacher.request(method, filled(path)).status_code
            assert got == 403, f"teacher {name}: {got}"


@pytest.fixture
def owned(own_school: School, world: World, clock: Clock) -> tuple[Staffed, dict[str, str]]:
    """Real rows of every kind in one institution, to be asked for from another one."""
    staffed = Staffed(own_school, world)
    learner, school = staffed.learner, own_school
    exam = class_exam(staffed, clock)
    finish(learner, school, school.concept("sw-vlan"), right=False)
    subject = school.subject("switching")
    paper = next(d for d in learner.get("/library").json()["items"] if d["kind"] == "study_guide")["id"]
    ids = {
        "session_id": learner.post("/sessions", {"concept_id": school.concept("sw-frame")}).json()["id"],
        "attempt_id": learner.post(f"/exams/{exam}/attempts").json().get("id", ""),
        "exam_id": exam,
        "question_id": school.question("sw-frame-q1"),
        "concept_id": school.concept("sw-frame"),
        "subject_id": subject,
        "document_id": paper,
        "class_id": staffed.group,
        "learner_id": str(learner.member_id),
        "membership_id": str(learner.member_id),
        "note_id": learner.post("/notes", {"body": "ملاحظة"}).json()["id"],
        "node_id": learner.post("/memory/mindmap", {"subject_id": subject, "label": "أصل"}).json()["id"],
        "mistake_id": learner.get("/mistakes").json()["items"][0]["id"],
        "item_id": learner.get("/memory").json()["items"][0]["id"],
        "run_id": learner.post("/labs/runs", {"lab_id": "network", "scenario_id": "vlan"}).json()["id"],
        "assignment_id": staffed.teacher.get("/studio/assignments").json()["items"][0]["id"],
        "department_id": staffed.admin.post("/studio/departments", {"name": "قسم"}).json()["items"][0]["id"],
        "slot_id": staffed.admin.post(
            "/studio/schedule",
            {"class_id": staffed.group, "weekday": 1, "start_minute": 540, "end_minute": 600, "room": "١"},
        ).json()["items"][0]["id"],
        "chapter_id": learner.get(f"/subjects/{subject}").json()["chapters"][0]["id"],
        "explanation_id": learner.get(f"/concepts/{school.concept('sw-frame')}").json()["explanations"][0]["id"],
        "highlight_id": learner.post(
            f"/library/{paper}/highlights", {"page_number": 2, "start_offset": 0, "end_offset": 5}
        ).json()["id"],
        "locus_id": learner.put(
            "/memory/palace",
            {"place": "desk", "position": 0, "concept_id": school.concept("sw-frame"), "image": "ظرف كبير"},
        ).json()["loci"][0]["id"],
        "answer_id": str(uuid.uuid4()),
        "page_number": "2",
    }
    assert all(ids.values()), ids
    return staffed, ids


BODIES: dict[str, object] = {
    "advanceSession": {"expected_step": "goal"},
    "answerSession": {"answer": {"kind": "unknown"}, "idempotency_key": "cross-tenant-1"},
    "answerQuestion": {"answer": {"kind": "unknown"}, "idempotency_key": "cross-tenant-2"},
    "answerReview": {
        "answer": {"kind": "unknown"},
        "idempotency_key": "cross-tenant-3",
        "question_id": str(uuid.uuid4()),
    },
    "saveExamAnswer": {"answer": None, "revision": 1},
    "confirmMistake": {"kind": "forgetting"},
    "updateNote": {"body": "x"},
    "updateMindmapNode": {"label": "x"},
    "appendLabEvents": {"events": [{"sequence": 0, "kind": "step"}]},
    "updatePlanItem": {"status": "done"},
    "addHighlight": {"page_number": 2, "start_offset": 0, "end_offset": 5},
    "updateDocument": {"title": "عنوان تاني"},
    "updateMember": {"status": "suspended"},
    "setAssignmentStatus": {"status": "closed"},
    "setQuestionStatus": {"status": "archived"},
    "gradeAnswer": {"points": 1},
    "updateDepartment": {"name": "قسم الشبكات"},
    "setClassMembers": {"learner_ids": []},
    "addChapter": {"title_ar": "فصل جديد", "title_en": "New chapter"},
    "updateChapter": {"title_ar": "فصل جديد", "title_en": "New chapter"},
    "replaceConceptLinks": {},
    "addExplanation": {"variant": "primary", "body": "شرح كامل للمفهوم"},
    "updateExplanation": {"variant": "primary", "body": "شرح كامل للمفهوم"},
}


def body_for(name: str, ids: dict[str, str]) -> object:
    match name:
        case "updateConcept":
            names = {"title_ar": "مفهوم جديد", "title_en": "New concept"}
            return {**names, "chapter_id": ids["chapter_id"], "summary": "ملخص كافي للمفهوم"}
        case "updateClass":
            return {"name": "مجموعة", "term": "الأول", "subject_id": ids["subject_id"]}
        case "updateScheduleSlot":
            slot = {"class_id": ids["class_id"], "weekday": 1, "start_minute": 540, "end_minute": 600}
            return {**slot, "room": "x"}
        case "updateAssignment":
            due = {"due_at": "2027-01-10T10:00:00Z", "target": 1}
            return {
                **due,
                "class_id": ids["class_id"],
                "title": "واجب جديد",
                "kind": "concept",
                "concept_id": ids["concept_id"],
            }
        case "updateQuestion":
            choices = [{"id": "a", "text": "١"}, {"id": "b", "text": "٢"}]
            key = {"payload": {"kind": "mcq", "options": choices}, "solution": {"option_ids": ["a"]}}
            words = {"prompt": "إيه وظيفة الجهاز ده؟", "explanation": "لأنه بيقرا العنوان"}
            return {**key, **words, "concept_id": ids["concept_id"], "difficulty": 1}
    return BODIES.get(name, {})


def test_another_institution_finds_nothing(
    owned: tuple[Staffed, dict[str, str]], world: World, database: Database
) -> None:
    """The attacker knows every id and holds each role in their own institution. 404 everywhere, and no row moves."""
    _, ids = owned
    elsewhere = world.tenant("مؤسسة تانية")
    attackers = [world.person(elsewhere, role) for role in ("student", "teacher", "institution_admin", "owner")]

    def fingerprint() -> list[tuple]:
        with database.admin() as connection:
            tables = connection.execute(
                "SELECT table_name FROM information_schema.columns WHERE table_schema = 'ascend'"
                " AND column_name = 'tenant_id' ORDER BY 1"
            ).fetchall()
            return [
                (t, connection.execute(
                    f"SELECT md5(coalesce(string_agg(x::text, '|' ORDER BY x::text), '')) FROM ascend.{t} x"
                    " WHERE tenant_id = %s", (owned[0].school.tenant_id,)
                ).fetchone())
                for (t,) in tables
            ]  # fmt: skip

    before, tried = fingerprint(), 0
    for name, method, path in OPERATIONS:
        if "{" not in path or name in {"updatePlanItem", "gradeAnswer"}:
            continue
        url = path.format(**ids)
        for person in attackers:
            response = person.request(method, url, json=body_for(name, ids))
            tried += 1
            assert response.status_code in {403, 404}, (
                f"{name} as {person.identifier}: {response.status_code} {response.text}"
            )
        allowed = [p for p in attackers if p.request(method, url, json=body_for(name, ids)).status_code == 404]
        assert allowed, f"{name}: every role was stopped before tenancy was tested"
    assert tried > 200 and fingerprint() == before


def test_foreign_ids_inside_a_body_are_refused_too(owned: tuple[Staffed, dict[str, str]], world: World) -> None:
    _, ids = owned
    elsewhere = world.tenant("مؤسسة تالتة")
    student, admin = world.person(elsewhere), world.person(elsewhere, "institution_admin")
    attempts = [
        student.post("/sessions", {"concept_id": ids["concept_id"]}),
        student.post("/notes", {"body": "x", "concept_id": ids["concept_id"]}),
        student.post("/memory/mindmap", {"subject_id": ids["subject_id"], "label": "x"}),
        student.post("/exams/custom", {"subject_id": ids["subject_id"], "question_count": 5, "minutes": 20}),
        student.put("/exam-dates", {"items": [{"subject_id": ids["subject_id"], "exam_on": "2027-01-10"}]}),
        admin.post("/studio/classes", body_for("updateClass", ids)),
        admin.post("/concepts", body_for("updateConcept", ids)),
        admin.post("/studio/questions", body_for("updateQuestion", ids)),
    ]
    refusals = [
        "not_found" if r.status_code == 404 else ",".join(d["code"] for d in r.json()["details"]) for r in attempts
    ]
    assert all(reason == "not_found" or reason.startswith("unknown_") for reason in refusals), refusals
    assert student.get("/exams/frequency", params={"subject_id": ids["subject_id"]}).status_code == 404
    assert student.get("/cortex/rescue", params={"subject_id": ids["subject_id"]}).status_code == 404
