from __future__ import annotations

import uuid

from conftest import Clock, Person, School, World

EVENING = {"start_minute": 17 * 60, "end_minute": 19 * 60, "kind": "study", "energy": "high"}
NIGHT = {"start_minute": 0, "end_minute": 7 * 60, "kind": "sleep"}


def practise(person: Person, school: School, code: str, *, right: bool = True) -> dict:
    question = person.get("/practice/next", params={"concept_id": school.concept(code)}).json()["question"]
    answer = (school.right if right else school.wrong)(question)
    body = {"answer": answer, "confidence": 2, "response_ms": 20000, "idempotency_key": uuid.uuid4().hex}
    return person.post(f"/practice/{question['id']}/answers", body).json()


def test_reviews_come_back_on_the_learning_curve(school: School, world: World, clock: Clock) -> None:
    person = world.person(school.tenant_id)
    practise(person, school, "sw-frame")
    gaps = []
    for _ in range(5):
        overview = person.get("/memory").json()
        item = overview["items"][0]
        gaps.append(item["interval_days"])
        assert overview["due"] == []
        clock.advance(days=item["interval_days"])
        person.sign_in()
        due = person.get("/memory").json()["due"]
        card = person.get(f"/memory/reviews/{due[0]['id']}").json()
        body = {
            "question_id": card["question"]["id"],
            "answer": school.right(card["question"]),
            "confidence": 2,
            "response_ms": 30000,
            "idempotency_key": uuid.uuid4().hex,
        }
        outcome = person.post(f"/memory/reviews/{due[0]['id']}/answers", body).json()
        assert outcome["next"]["reasons"]
    assert gaps[0] == 1 and gaps == sorted(gaps) and gaps[-1] >= 14


def test_forgetting_brings_the_card_back_tomorrow(school: School, world: World, clock: Clock) -> None:
    person = world.person(school.tenant_id)
    practise(person, school, "sw-frame")
    clock.advance(days=1)
    person.sign_in()
    item = person.get("/memory").json()["due"][0]
    card = person.get(f"/memory/reviews/{item['id']}").json()
    body = {
        "question_id": card["question"]["id"],
        "answer": {"kind": "unknown"},
        "idempotency_key": uuid.uuid4().hex,
    }
    outcome = person.post(f"/memory/reviews/{item['id']}/answers", body).json()
    assert outcome["next"]["rating"] == "again" and outcome["next"]["interval_days"] == 1
    assert outcome["feedback"]["solution"] and outcome["mistake"]["status"] == "suspected"


def test_mind_map_and_memory_palace_belong_to_their_learner(school: School, world: World) -> None:
    person, other = world.person(school.tenant_id), world.person(school.tenant_id)
    subject = school.subject("switching")
    root = person.post("/memory/mindmap", {"subject_id": subject, "label": "السويتش"}).json()
    child = person.post(
        "/memory/mindmap",
        {"subject_id": subject, "label": "بيتعلم", "parent_id": root["id"], "concept_id": school.concept("sw-frame")},
    ).json()
    circle = person.patch(f"/memory/mindmap/{root['id']}", {"parent_id": child["id"]})
    assert circle.status_code == 422, "a map cannot loop back on itself"
    assert other.get("/memory/mindmap", params={"subject_id": subject}).json()["nodes"] == []
    assert other.delete(f"/memory/mindmap/{root['id']}").status_code == 404
    assert person.delete(f"/memory/mindmap/{root['id']}").status_code == 204
    assert person.get("/memory/mindmap", params={"subject_id": subject}).json()["nodes"] == []
    place = {"place": "desk", "position": 1, "concept_id": school.concept("sw-frame"), "image": "ظرف على المكتب"}
    palace = person.put("/memory/palace", place).json()
    assert [locus["place"] for locus in palace["loci"]] == ["desk"]
    assert other.get("/memory/palace").json()["loci"] == []


def test_the_plan_respects_sleep_work_and_the_available_hours(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    assert person.get("/plan").json()["needs_availability"] is True
    spans = [{"weekday": day, **span} for day in range(7) for span in (EVENING, NIGHT)]
    spans.append({"weekday": 0, "start_minute": 18 * 60, "end_minute": 19 * 60, "kind": "work"})
    assert person.put("/availability", {"spans": spans}).status_code == 200
    plan = person.post("/plan", {"days": 7}).json()
    items = [item for day in plan["days"] for item in day["items"]]
    assert items and all(i["start_minute"] >= 17 * 60 and i["start_minute"] + i["minutes"] <= 19 * 60 for i in items)
    monday = [i for i in items if i["plan_on"] == "2026-12-21"]
    assert all(i["start_minute"] + i["minutes"] <= 18 * 60 for i in monday), "work is not study time"
    assert all(i["reasons"] for i in items if i["kind"] != "break")
    learn = next(i for i in items if i["kind"] == "learn")
    done = person.patch(f"/plan/items/{learn['id']}", {"status": "done"}).json()
    assert done["status"] == "done"
    again = person.post("/plan", {"days": 7}).json()
    kept = [i for day in again["days"] for i in day["items"] if i["id"] == learn["id"]]
    assert kept and kept[0]["status"] == "done", "replanning never erases finished work"


def test_impossible_availability_is_refused(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    backwards = {"weekday": 0, "start_minute": 600, "end_minute": 540, "kind": "study"}
    assert person.put("/availability", {"spans": [backwards]}).status_code == 422
    no_night = [{"weekday": day, "start_minute": 0, "end_minute": 1440, "kind": "study"} for day in range(7)]
    person.put("/availability", {"spans": no_night})
    plan = person.post("/plan", {"days": 3}).json()
    assert all(day["study_minutes"] <= 8 * 60 for day in plan["days"]), "a day is never filled to the brim"


def test_missions_count_only_work_done_after_they_were_issued(school: School, world: World, clock: Clock) -> None:
    person = world.person(school.tenant_id)
    before = person.get("/missions").json()["items"]
    assert before and all(item["progress"] == 0 and item["reasons"] for item in before)
    first = next(item for item in before if item["kind"] == "understand")
    clock.advance(minutes=1)
    code = next(code for code, key in school.made.concepts.items() if str(key) == first["concept_id"])
    from test_learning_flow import finish

    finish(person, school, school.concept(code))
    after = {item["id"]: item for item in person.get("/missions").json()["items"]}
    assert after[first["id"]]["completed_at"]


def test_a_lab_run_is_replayable_and_counts_real_predictions(school: School, world: World) -> None:
    person, other = world.person(school.tenant_id), world.person(school.tenant_id)
    run = person.post("/labs/runs", {"lab_id": "network", "scenario_id": "vlan", "inputs": {"vlanB": 10}}).json()
    events = [
        {"sequence": 0, "kind": "prediction", "payload": {"at": 0, "option": "b", "correct": True}},
        {"sequence": 1, "kind": "step", "payload": {}},
        {"sequence": 2, "kind": "prediction", "payload": {"at": 1, "option": "c", "correct": False}},
        {"sequence": 3, "kind": "step", "payload": {}},
    ]
    assert person.post(f"/labs/runs/{run['id']}/events", {"events": events[:2]}).status_code == 200
    repeated = person.post(f"/labs/runs/{run['id']}/events", {"events": events})  # the network dropped the reply
    assert repeated.status_code == 200
    person.post(f"/labs/runs/{run['id']}/events", {"events": [{"sequence": 5, "kind": "step", "payload": {}}]})
    assert person.post(f"/labs/runs/{run['id']}/complete").status_code == 409, "event 4 never arrived"
    person.post(f"/labs/runs/{run['id']}/events", {"events": [{"sequence": 4, "kind": "back", "payload": {}}]})
    assert other.get(f"/labs/runs/{run['id']}").status_code == 404
    done = person.post(f"/labs/runs/{run['id']}/complete").json()
    assert done["status"] == "completed" and (done["predictions_correct"], done["predictions_total"]) == (1, 2)
    replay = person.get(f"/labs/runs/{run['id']}").json()
    assert [event["sequence"] for event in replay["events"]] == [0, 1, 2, 3, 4, 5] and replay["inputs"] == {"vlanB": 10}
    labs = {lab["lab_id"]: lab for lab in person.get("/labs").json()["items"]}
    assert labs["network"]["completed"] == ["vlan"] and len(labs) == 7
    assert person.post("/labs/runs", {"lab_id": "network", "scenario_id": "nope"}).status_code == 404
