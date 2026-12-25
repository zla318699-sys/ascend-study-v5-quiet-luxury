"""The learning contract, checked over HTTP exactly as a browser would use it."""

from __future__ import annotations

import json
import uuid

import pytest
from conftest import Clock, Person, School, World


def start(person: Person, concept: str, **extra: object) -> dict:
    response = person.post("/sessions", {"concept_id": concept, **extra})
    assert response.status_code == 201, response.text
    return response.json()


def move(person: Person, view: dict, **extra: object) -> dict:
    response = person.post(f"/sessions/{view['id']}/advance", {"expected_step": view["step"], **extra})
    assert response.status_code == 200, response.text
    return response.json()


def reply(person: Person, view: dict, answer: dict, key: str = "") -> dict:
    body = {"answer": answer, "confidence": 2, "response_ms": 9000, "idempotency_key": key or uuid.uuid4().hex}
    response = person.post(f"/sessions/{view['id']}/answers", body)
    assert response.status_code == 200, response.text
    return response.json()


def finish(person: Person, school: School, concept: str, *, right: bool = True, **extra: object) -> list[dict]:
    seen = [view := start(person, concept, **extra)]
    while view["step"] != "done":
        if view["step"] == "answer":
            answer = (school.right if right else school.wrong)(view["question"])
            view = reply(person, view, answer)
        else:
            view = move(person, view)
        seen.append(view)
    return seen


def test_a_session_walks_every_step_and_ends_with_a_scheduled_review(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    seen = finish(person, school, school.concept("sw-frame"), goal="أفهم أجزاء الإطار")
    steps = [view["step"] for view in seen]
    assert steps[:6] == ["goal", "explain", "model", "pause", "recall", "answer"]
    assert steps[-1] == "done" and {"analysis", "correction", "connect", "map", "schedule"} <= set(steps)
    explained = next(view for view in seen if view["step"] == "explain")
    assert explained["explanation"]["source"]["page_number"] >= 2 and explained["explanation"]["synthetic"] is True
    assert next(view for view in seen if view["step"] == "model")["visual"]["steps"]
    result = seen[-1]["result"]
    assert result["before"] == "unseen" and result["after"]["state"] == "learning"
    assert result["answered"] == result["correct"] == 2
    schedule = person.get(f"/memory/concepts/{school.concept('sw-frame')}").json()
    assert schedule["item"]["interval_days"] == 1 and schedule["item"]["due_on"] == "2026-12-22"


def test_nothing_about_the_answer_is_visible_before_the_attempt(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    view = start(person, school.concept("sw-mac-table"))
    while view["step"] != "answer":
        view = move(person, view)
        if view["step"] in {"recall", "answer"}:  # closed book: the explanation and the figure go away too
            assert view["explanation"] is None and view["visual"] is None and view["feedback"] is None
    text = json.dumps(view, ensure_ascii=False)
    seed = school.made.keys[uuid.UUID(view["question"]["id"])]
    assert "solution" not in text and "rubric" not in text and seed.why not in text
    listed = person.get("/questions", params={"concept_id": school.concept("sw-mac-table")}).json()["items"]
    assert len(listed) == 3 and all("solution" not in item and "explanation" not in item for item in listed)
    after = reply(person, view, {"kind": "unknown"})
    assert after["feedback"]["explanation"] == seed.why and after["feedback"]["result"] == "incorrect"


def test_a_wrong_answer_leads_to_another_explanation_and_a_retest(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    seen = finish(person, school, school.concept("sw-vlan"), right=False)
    again = [view for view in seen if view["step"] == "reteach"]
    assert again and [view["explanation"]["variant"] for view in again] == ["alternate", "analogy"][: len(again)]
    mistakes = person.get("/mistakes").json()["items"]
    assert mistakes and all(item["status"] == "suspected" and item["remedy"] == [] for item in mistakes)
    assert all(item["suspects"] and item["suspects"][0]["reasons"] for item in mistakes)
    chosen = mistakes[0]["suspects"][0]["kind"]
    done = person.post(f"/mistakes/{mistakes[0]['id']}/confirm", {"kind": chosen, "note": "كنت مستعجل"}).json()
    assert done["status"] == "confirmed" and done["remedy"] and done["learner_note"] == "كنت مستعجل"


def test_the_strategy_profile_changes_how_a_session_explains_again(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    seen = finish(person, school, school.concept("sw-vlan"), right=False, explanation="analogy")
    assert next(v for v in seen if v["step"] == "reteach")["explanation"]["variant"] == "analogy"
    seen = finish(person, school, school.concept("sw-frame"), explanation="practice")
    assert seen[-1]["result"]["answered"] == 3


def test_the_server_rejects_skipped_and_repeated_steps(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    view = start(person, school.concept("sw-frame"))
    skipped = person.post(f"/sessions/{view['id']}/advance", {"expected_step": "recall"})
    assert skipped.status_code == 409 and skipped.json()["code"] == "step_mismatch"
    early = {"answer": {"kind": "unknown"}, "idempotency_key": uuid.uuid4().hex}
    assert person.post(f"/sessions/{view['id']}/answers", early).status_code == 409
    move(person, view)
    assert person.post(f"/sessions/{view['id']}/advance", {"expected_step": "goal"}).status_code == 409


def test_a_repeated_answer_request_counts_once(school: School, world: World) -> None:
    person = world.person(school.tenant_id)
    question = person.get("/practice/next", params={"concept_id": school.concept("sw-frame")}).json()["question"]
    body = {"answer": school.right(question), "confidence": 3, "idempotency_key": "same-request-1"}
    first, second = (person.post(f"/practice/{question['id']}/answers", body) for _ in range(2))
    assert first.status_code == second.status_code == 200
    assert first.json() == second.json() and first.json()["mastery"]["attempts"] == 1
    other = person.post(f"/practice/{question['id']}/answers", {**body, "answer": {"kind": "unknown"}})
    assert other.json() == first.json(), "the first answer sent under a key is the one that counts"


def test_mastery_needs_separate_days_and_never_one_good_evening(school: School, world: World, clock: Clock) -> None:
    person = world.person(school.tenant_id)
    concept = school.concept("sw-frame")
    for _ in range(4):
        state = finish(person, school, concept)[-1]["result"]["after"]
    assert state["attempts"] == 8 and state["correct"] == 8
    assert state["state"] != "mastered" and state["missing"]
    for days in (1, 4, 7, 14):
        clock.advance(days=days)
        person.sign_in()
        state = finish(person, school, concept)[-1]["result"]["after"]
    assert state["state"] == "mastered" and state["mastered_at"]
    kinds = {item["kind"] for item in person.get("/achievements").json()["items"]}
    assert "crystal" in kinds
    clock.advance(days=5)
    person.sign_in()
    for _ in range(2):  # failing again takes the light away; the crystal already earned stays
        after = finish(person, school, concept, right=False)[-1]["result"]["after"]
    assert after["state"] in {"weak", "learning"}


def test_pausing_and_resuming_keeps_the_place(school: School, world: World, clock: Clock) -> None:
    person = world.person(school.tenant_id)
    view = move(person, start(person, school.concept("cpu-parts")))
    clock.advance(minutes=4)
    paused = person.post(f"/sessions/{view['id']}/pause").json()
    assert paused["status"] == "paused" and 230 <= paused["active_seconds"] <= 250
    clock.advance(hours=5)
    assert person.post(f"/sessions/{view['id']}/advance", {"expected_step": "explain"}).status_code == 409
    again = person.post(f"/sessions/{view['id']}/resume").json()
    assert (again["status"], again["step"]) == ("active", "explain") and again["active_seconds"] <= 250
    assert person.get("/sessions/current").json()["session"]["id"] == view["id"]
    assert person.post(f"/sessions/{view['id']}/abandon").status_code == 204
    assert person.get("/sessions/current").json()["session"] is None


@pytest.mark.parametrize("path", ["/sessions/{id}", "/sessions/{id}/advance", "/mistakes/{id}/confirm"])
def test_classmates_cannot_touch_each_others_work(school: School, world: World, path: str) -> None:
    owner, other = world.person(school.tenant_id), world.person(school.tenant_id)
    view = finish(owner, school, school.concept("sw-vlan"), right=False)[-1]
    target = owner.get("/mistakes").json()["items"][0]["id"] if "mistakes" in path else view["id"]
    url = path.replace("{id}", target)
    body = {"expected_step": "goal"} if "advance" in path else {"kind": "forgetting"}
    response = other.post(url, body) if url.endswith(("advance", "confirm")) else other.get(url)
    assert response.status_code == 404
