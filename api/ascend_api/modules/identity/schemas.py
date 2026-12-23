from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal, Self
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, StringConstraints, field_validator, model_validator

from ascend_api.core.http import DTO

RoleName = Literal["student", "teacher", "institution_admin", "owner"]
AssignableRole = Literal["student", "teacher", "institution_admin"]
Palette = Literal["serenity", "heritage", "cocoa", "golden", "espresso", "ocean"]
StudyMode = Literal["focus", "explore", "revision", "exam", "relaxed", "challenge"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Identifier = Annotated[
    str,
    StringConstraints(strip_whitespace=True, to_lower=True, min_length=3, max_length=254, pattern=r"^\S+$"),
]


class Login(DTO):
    identifier: Identifier
    password: SecretStr = Field(min_length=1, max_length=1024)


class Csrf(DTO):
    csrf_token: str = Field(min_length=32, max_length=512)


class MembershipSelection(DTO):
    membership_id: uuid.UUID


class MembershipView(MembershipSelection):
    tenant_id: uuid.UUID
    tenant_name: str = Field(min_length=1, max_length=160)
    role: RoleName


class SessionView(DTO):
    user_id: uuid.UUID
    display_name: str
    must_change_password: bool
    memberships: list[MembershipView] = Field(min_length=1)
    active_membership_id: uuid.UUID | None

    @model_validator(mode="after")
    def active_belongs_to_user(self) -> Self:
        ids = [item.membership_id for item in self.memberships]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate membership")
        if self.active_membership_id is not None and self.active_membership_id not in ids:
            raise ValueError("active membership does not belong to the user")
        return self


class PasswordChange(DTO):
    current_password: SecretStr = Field(min_length=1, max_length=1024)
    new_password: SecretStr = Field(min_length=1, max_length=1024)


class MemberView(DTO):
    membership_id: uuid.UUID
    display_name: str
    role: RoleName
    status: Literal["active", "suspended"]


class MemberPage(DTO):
    items: list[MemberView]
    next_cursor: str | None = Field(max_length=512)


class MemberCreate(DTO):
    identifier: Identifier
    display_name: Name
    role: AssignableRole


class MemberCreated(DTO):
    member: MemberView
    temporary_password: str = Field(description="Shown once. The member must change it at first sign-in.")


class MemberUpdate(DTO):
    role: AssignableRole | None = None
    status: Literal["active", "suspended"] | None = None

    @model_validator(mode="after")
    def something_changes(self) -> Self:
        if self.role is None and self.status is None:
            raise ValueError("nothing to change")
        return self


class TenantView(DTO):
    id: uuid.UUID
    name: str
    synthetic: bool


class TenantUpdate(DTO):
    name: Name


class AuditView(DTO):
    id: int
    action: str
    actor_name: str | None
    target_type: str | None
    target_id: str | None
    details: dict[str, Any]
    created_at: datetime


class AuditPage(DTO):
    items: list[AuditView]
    next_cursor: str | None


class UserSettings(DTO):
    """Per-user preferences. Only palette, theme and locale are mirrored on the device, to avoid a flash."""

    locale: Literal["ar", "en"] = "ar"
    palette: Palette = "heritage"
    theme: Literal["dark", "light", "system"] = "system"
    digits: Literal["latin", "arabic"] = "latin"
    time_zone: str = "Africa/Cairo"
    graphics: Literal["auto", "lite", "balanced", "ultra"] = "auto"
    motion: Literal["system", "full", "reduced"] = "system"
    study_mode: StudyMode = "focus"
    nova_enabled: bool = True
    room_scene: bool = True
    review_intervals: list[int] = Field(default=[1, 4, 7, 14, 30, 60], min_length=2, max_length=10)
    session_minutes: int = Field(default=30, ge=10, le=90)
    daily_minutes: int = Field(default=120, ge=20, le=600)
    break_minutes: int = Field(default=10, ge=5, le=30)
    pinned_labels: bool = False

    @field_validator("time_zone")
    @classmethod
    def known_zone(cls, value: str) -> str:
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as error:
            raise ValueError("unknown time zone") from error
        return value

    @field_validator("review_intervals")
    @classmethod
    def growing(cls, value: list[int]) -> list[int]:
        if any(day < 1 or day > 180 for day in value) or any(
            b <= a for a, b in zip(value, value[1:], strict=False)
        ):
            raise ValueError("intervals must be growing whole days between 1 and 180")
        return value
