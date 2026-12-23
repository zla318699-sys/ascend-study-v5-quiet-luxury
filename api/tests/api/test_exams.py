from __future__ import annotations

import uuid

from conftest import Clock, Person, School, World


def begin(person: Person, exam_id: str) -> dict:
    response = person.post(f"/exams/{exam_id}/attempts")
    assert response.status_code in {200, 201}, response.text
    return response.json()


def save(person: Person, attempt: dict, item: dict, answer: dict | None, revision: int = 1):
    body = {"answer": answer, "revision": revision, "confidence": 2}
    return person.put(f"/exams/attempts/{attempt['id']}/answers/{item['question']['id']}", body)


def historical(school: School, subject: str = "switching", year: int = 2024) -> str:
    return str(school.made.exams[subject, "historical", year])


def test_the_server_owns_the_clock_and_the_grade(school: School, world: World, clock: Clock) -> None:
    person = world.person(school.tenant_id)
    attempt = begin(person, historical(school))
    total = attempt["remaining_seconds"]
    assert all("solution" not in item["question"] for item in attempt["items"])
    clock.advance(minutes=5)
    again = person.get(f"/exams/attempts/{attempt['id']}").json()
    assert again["remaining_seconds"] == total - 300
    assert begin(person, historical(school))["id"] == attempt["id"], "a second start returns the running attempt"
    receipt = save(person, attempt, attempt["items"][0], school.right(attempt["items"][0]["question"]))
    assert receipt.status_code == 200 and receipt.json()["revision"] == 1
    clock.advance(seconds=total)
    late = save(person, attempt, attempt["items"][1], school.right(attempt["items"][1]["question"]))
    assert late.status_code == 409 and late.json()["code"] == "exam_closed"
    result = person.get(f"/exams/attempts/{attempt['id']}/result").json()
    assert result["submitted_by"] == "deadline" and result["earned"] == attempt["items"][0]["points"]


def test_an_older_tab_cannot_overwrite_a_newer_answer(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    attempt = begin(person, historical(school))
    item = attempt["items"][0]
    assert save(person, attempt, item, school.right(item["question"]), 5).status_code == 200
    stale = save(person, attempt, item, school.wrong(item["question"]), 3)
    assert stale.status_code == 200 and stale.json()["revision"] == 5
    kept = person.get(f"/exams/attempts/{attempt['id']}").json()["items"][0]
    assert kept["answer"] == school.right(item["question"]) and kept["revision"] == 5


def test_grading_feedback_and_mistakes_follow_the_hand_in(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    attempt = begin(person, historical(school))
    assert person.get(f"/exams/attempts/{attempt['id']}/result").status_code == 409
    for index, item in enumerate(attempt["items"]):
        answer = school.wrong(item["question"]) if index == 0 else school.right(item["question"])
        assert save(person, attempt, item, answer).status_code == 200
    result = person.post(f"/exams/attempts/{attempt['id']}/submit").json()
    assert 0 < result["percent"] < 100 and result["submitted_by"] == "learner"
    assert all(item["feedback"]["explanation"] for item in result["items"])
    assert sum(row["points"] for row in result["by_concept"]) == result["max_score"]
    assert len(person.get("/mistakes").json()["items"]) == 1
    assert person.post(f"/exams/attempts/{attempt['id']}/submit").json() == result, "a second hand-in changes nothing"
    late = save(person, attempt, attempt["items"][0], school.right(attempt["items"][0]["question"]), 9)
    assert late.status_code == 409


def test_solution_papers_stay_locked_until_the_paper_is_handed_in(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    papers = person.get("/library", params={"subject_id": school.subject("switching")}).json()["items"]
    exam = next(d for d in papers if d["kind"] == "exam" and d["year"] == 2024)
    solution = next(d for d in papers if d["kind"] == "exam_solution" and d["year"] == 2024)
    assert solution["locked"] is True and exam["locked"] is False
    blocked = person.get(f"/library/{solution['id']}/pages/1")
    assert blocked.status_code == 409 and blocked.json()["code"] == "attempt_required"
    hits = person.get("/library/search", params={"q": "الحل"}).json()["items"]
    assert all(hit["document_id"] != solution["id"] for hit in hits)
    attempt = begin(person, historical(school))
    assert person.get(f"/library/{solution['id']}/pages/1").status_code == 409
    person.post(f"/exams/attempts/{attempt['id']}/submit")
    opened = person.get(f"/library/{solution['id']}/pages/1")
    assert opened.status_code == 200 and opened.json()["body"]
    assert person.get(f"/library/{solution['id']}").json()["locked"] is False


def test_a_study_session_cannot_be_used_to_cheat_in_a_running_exam(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    begin(person, historical(school))
    response = person.post("/sessions", {"concept_id": school.concept("sw-frame")})
    assert response.status_code == 409 and response.json()["code"] == "exam_in_progress"


def test_custom_exams_draw_from_the_bank_and_say_when_it_is_too_small(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    made = person.post("/exams/custom", {"subject_id": school.subject("switching"), "question_count": 8, "minutes": 20})
    assert made.status_code == 201 and made.json()["question_count"] == 8 and made.json()["kind"] == "custom"
    attempt = begin(person, made.json()["id"])
    assert len({item["question"]["concept_id"] for item in attempt["items"]}) >= 5
    other = world.person(school.tenant_id)
    assert other.post(f"/exams/{made.json()['id']}/attempts").status_code == 404
    many = other.post("/exams/custom", {"subject_id": school.subject("databases"), "question_count": 30, "minutes": 60})
    assert many.status_code == 409 and many.json()["code"] == "not_enough_questions"


def test_topic_frequency_counts_past_papers_and_predicts_nothing(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    report = person.get("/exams/frequency", params={"subject_id": school.subject("switching")}).json()
    assert report["papers"] == 3 and report["synthetic"] is True
    asked = [row for row in report["topics"] if row["papers"]]
    assert asked and all(row["papers"] <= 3 and len(row["years"]) == row["papers"] for row in asked)
    assert not {"probability", "prediction", "likely"} & set(report["topics"][0])


def test_confidence_and_flags_survive_a_reload(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    attempt = begin(person, historical(school, "databases", 2023))
    item = attempt["items"][0]
    body = {"answer": None, "revision": 1, "flagged": True, "confidence": 1}
    person.put(f"/exams/attempts/{attempt['id']}/answers/{item['question']['id']}", body)
    kept = person.get(f"/exams/attempts/{attempt['id']}").json()["items"][0]
    assert (kept["flagged"], kept["confidence"], kept["answer"]) == (True, 1, None)
    unknown = person.put(f"/exams/attempts/{attempt['id']}/answers/{uuid.uuid4()}", body)
    assert unknown.status_code == 404
