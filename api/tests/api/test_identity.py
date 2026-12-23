from __future__ import annotations

import uuid

import pytest
from conftest import ORIGIN, PASSWORD, Clock, Database, World

SESSION = "__Host-ascend-v5"


def test_sign_in_sets_only_hardened_host_cookies(world: World) -> None:
    person = world.person(world.tenant(), signed_in=False)
    person.refresh()
    response = person.post("/auth/login", {"identifier": person.identifier.upper(), "password": PASSWORD})
    assert response.status_code == 204
    cookies = response.headers.get_list("set-cookie")
    assert len(cookies) == 2
    for cookie in cookies:
        assert cookie.startswith("__Host-ascend-v5")
        assert {"HttpOnly", "Secure", "Path=/", "SameSite=strict"} <= {
            part.strip() for part in cookie.split(";")
        }
        assert "Domain" not in cookie
    session = person.get("/auth/session").json()
    assert session["active_membership_id"] == str(person.member_id)
    assert [item["role"] for item in session["memberships"]] == ["student"]


def test_the_database_stores_only_a_token_hash(world: World, database: Database) -> None:
    person = world.person(world.tenant())
    token = person.client.cookies[SESSION]
    with database.admin() as connection:
        rows = connection.execute("SELECT token_hash FROM ascend.sessions").fetchall()
    assert all(len(row[0]) == 32 and token.encode() not in bytes(row[0]) for row in rows)


@pytest.mark.parametrize("identifier", [None, "nobody@synthetic.test"])
def test_failures_are_indistinguishable(world: World, identifier: str | None) -> None:
    person = world.person(world.tenant(), signed_in=False)
    person.refresh()
    body = {"identifier": identifier or person.identifier, "password": "wrong-password-value"}
    response = person.post("/auth/login", body)
    assert response.status_code == 401
    assert response.json() == {
        "code": "invalid_credentials",
        "message": "بيانات الدخول غير صحيحة.",
        "details": [],
    }


def test_repeated_failures_are_rate_limited_and_recover(world: World, clock: Clock) -> None:
    person = world.person(world.tenant(), signed_in=False)
    person.refresh()
    body = {"identifier": person.identifier, "password": "wrong-password-value"}
    codes = [person.post("/auth/login", body).status_code for _ in range(9)]
    assert codes == [401] * 8 + [429]
    blocked = person.post("/auth/login", {**body, "password": PASSWORD})
    assert blocked.status_code == 429 and 0 < int(blocked.headers["retry-after"]) <= 900
    clock.advance(minutes=16)
    assert person.post("/auth/login", {**body, "password": PASSWORD}).status_code == 204


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://evil.test"},
        {"Origin": ""},
        {"X-CSRF-Token": "x" * 40},
        {"X-CSRF-Token": ""},
        {"Sec-Fetch-Site": "cross-site"},
    ],
)
def test_state_changes_need_origin_and_csrf(world: World, headers: dict[str, str]) -> None:
    person = world.person(world.tenant())
    response = person.request("PUT", "/settings", json={}, headers=headers)
    assert (response.status_code, response.json()["code"]) == (403, "csrf_failed")


def test_csrf_token_is_bound_to_the_session(world: World) -> None:
    tenant = world.tenant()
    first, second = world.person(tenant), world.person(tenant)
    first.client.cookies.set("__Host-ascend-v5-csrf", second.csrf, domain="study.test", path="/")
    first.csrf = second.csrf
    assert first.put("/settings", {}).status_code == 403


def test_logout_revokes_the_session_on_the_server(world: World) -> None:
    person = world.person(world.tenant())
    token = person.client.cookies[SESSION]
    assert person.post("/auth/logout").status_code == 204
    person.client.cookies.set(SESSION, token, domain="study.test", path="/")
    assert person.get("/auth/session").status_code == 401


def test_sessions_expire_when_idle_and_absolutely(world: World, clock: Clock) -> None:
    person = world.person(world.tenant())
    for _ in range(4):
        clock.advance(days=6)
        assert person.get("/auth/session").status_code == 200
    clock.advance(days=6, minutes=1)
    assert person.get("/auth/session").status_code == 401, "30 days is the absolute limit"
    idle = world.person(world.tenant())
    clock.advance(days=7, minutes=1)
    assert idle.get("/auth/session").status_code == 401


def test_workspace_must_be_chosen_when_there_are_several(world: World) -> None:
    first, second = world.tenant("الأول"), world.tenant("الثاني")
    person = world.person(first, signed_in=False)
    other = world.join(person, second, "teacher")
    person.sign_in()
    session = person.get("/auth/session").json()
    assert session["active_membership_id"] is None and len(session["memberships"]) == 2
    assert person.get("/members").json()["code"] == "membership_required"
    before = person.client.cookies[SESSION]
    assert person.post("/auth/membership", {"membership_id": str(other)}).status_code == 204
    assert person.client.cookies[SESSION] != before, "the token rotates with the privilege change"
    person.refresh()
    assert person.get("/members").status_code == 200


def test_foreign_membership_looks_unknown(world: World) -> None:
    person, stranger = world.person(world.tenant()), world.person(world.tenant(), "owner")
    for target in (stranger.member_id, uuid.uuid4()):
        response = person.post("/auth/membership", {"membership_id": str(target)})
        assert (response.status_code, response.json()["code"]) == (404, "not_found")


def test_owner_changes_a_role_and_ends_that_members_sessions(world: World) -> None:
    tenant = world.tenant()
    owner, member = world.person(tenant, "owner"), world.person(tenant, "student")
    changed = owner.patch(f"/members/{member.member_id}", {"role": "teacher"})
    assert changed.status_code == 200 and changed.json()["role"] == "teacher"
    assert member.get("/auth/session").status_code == 401
    actions = [item["action"] for item in owner.get("/audit").json()["items"]]
    assert "member.updated" in actions


def test_privilege_escalation_is_refused(world: World) -> None:
    tenant = world.tenant()
    owner, admin, peer, student = (
        world.person(tenant, role) for role in ("owner", "institution_admin", "institution_admin", "student")
    )
    assert owner.patch(f"/members/{owner.member_id}", {"role": "student"}).status_code == 403
    assert owner.patch(f"/members/{student.member_id}", {"role": "owner"}).status_code == 422
    assert admin.patch(f"/members/{student.member_id}", {"role": "teacher"}).status_code == 403
    assert admin.patch(f"/members/{peer.member_id}", {"status": "suspended"}).status_code == 403
    assert admin.patch(f"/members/{owner.member_id}", {"status": "suspended"}).status_code == 403
    assert student.patch(f"/members/{student.member_id}", {"role": "teacher"}).status_code == 403
    assert admin.patch(f"/members/{student.member_id}", {"status": "suspended"}).status_code == 200
    assert student.get("/auth/session").status_code == 401


def test_added_members_must_replace_the_temporary_password(world: World) -> None:
    tenant = world.tenant()
    owner = world.person(tenant, "owner")
    body = {
        "identifier": f"new-{uuid.uuid4().hex[:8]}@synthetic.test",
        "display_name": "طالب جديد",
        "role": "student",
    }
    created = owner.post("/members", body)
    assert created.status_code == 201
    assert owner.post("/members", body).status_code == 409
    member = world.person(tenant, signed_in=False)
    member.identifier = body["identifier"]
    temporary = created.json()["temporary_password"]
    member.sign_in(temporary)
    assert member.get("/members").json()["code"] == "password_change_required"
    weak = member.post("/auth/password", {"current_password": temporary, "new_password": "short"})
    assert (weak.status_code, weak.json()["code"]) == (422, "weak_password")
    fresh = "a-much-better-password"
    assert (
        member.post("/auth/password", {"current_password": temporary, "new_password": fresh}).status_code
        == 204
    )
    member.refresh()
    assert member.get("/auth/session").json()["must_change_password"] is False


def test_changing_a_password_ends_other_sessions(world: World) -> None:
    person = world.person(world.tenant())
    other = world.person(person.tenant_id, signed_in=False)
    other.identifier = person.identifier
    other.sign_in()
    body = {"current_password": PASSWORD, "new_password": "another-long-password"}
    assert person.post("/auth/password", body).status_code == 204
    assert other.get("/auth/session").status_code == 401
    assert person.get("/auth/session").status_code == 200


def test_settings_round_trip_and_reject_bad_values(world: World) -> None:
    person = world.person(world.tenant())
    value = person.get("/settings").json()
    assert (value["locale"], value["palette"], value["review_intervals"]) == (
        "ar",
        "heritage",
        [1, 4, 7, 14, 30, 60],
    )
    value |= {"palette": "ocean", "theme": "dark", "review_intervals": [1, 3, 9]}
    assert person.put("/settings", value).json() == value
    assert person.get("/settings").json() == value
    for bad in (
        {"time_zone": "Mars/Base"},
        {"review_intervals": [4, 1]},
        {"palette": "neon"},
        {"surprise": 1},
    ):
        assert person.put("/settings", {**value, **bad}).status_code == 422


def test_member_directory_is_paged_and_scoped(world: World) -> None:
    tenant, elsewhere = world.tenant(), world.tenant()
    owner = world.person(tenant, "owner", name="مالك")
    for index in range(5):
        world.person(tenant, "student", name=f"طالب {index}", signed_in=False)
    world.person(elsewhere, "student", name="غريب", signed_in=False)
    names, cursor = [], None
    for _ in range(10):
        page = owner.get("/members", params={"limit": 2, **({"cursor": cursor} if cursor else {})}).json()
        names += [item["display_name"] for item in page["items"]]
        cursor = page["next_cursor"]
        if cursor is None:
            break
    assert len(names) == len(set(names)) == 6 and "غريب" not in names
    assert owner.get("/members", params={"cursor": "bm90LWEtY3Vyc29y"}).status_code == 422


def test_errors_never_echo_input_and_speak_both_languages(world: World) -> None:
    person = world.person(world.tenant(), signed_in=False)
    person.refresh()
    response = person.post("/auth/login", {"identifier": "a b", "password": "hunter2-secret"})
    assert response.status_code == 422 and "hunter2" not in response.text
    english = person.get("/auth/session", headers={"Accept-Language": "en"}).json()
    assert english["message"] == "Sign in to continue."
    missing = person.get("/nothing")
    assert missing.status_code == 404 and missing.headers["cache-control"] == "no-store"
    assert "frame-ancestors 'none'" in missing.headers["content-security-policy"]


def test_origin_constant_is_https() -> None:
    assert ORIGIN.startswith("https://")
