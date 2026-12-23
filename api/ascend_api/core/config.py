"""Runtime configuration. Everything comes from the environment; a missing or weak value stops start-up."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True, hide_input_in_errors=True)

    environment: Literal["development", "test", "production"] = "development"
    app_dsn: SecretStr
    secret_key: SecretStr
    allowed_origins: frozenset[str]
    storage_dir: Path = ROOT / "storage"
    web_dist: Path = ROOT / "web" / "dist"
    session_idle_days: int = Field(default=7, ge=1, le=30)
    session_absolute_days: int = Field(default=30, ge=1, le=90)
    max_upload_bytes: int = Field(default=25 * 1024 * 1024, ge=1024)
    max_pdf_pages: int = Field(default=1500, ge=1)
    pool_size: int = Field(default=5, ge=1, le=50)

    @field_validator("secret_key")
    @classmethod
    def strong_key(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 64:
            raise ValueError("ASCEND_V5_SECRET_KEY needs at least 32 random bytes, hex encoded")
        return value

    @field_validator("allowed_origins")
    @classmethod
    def exact_origins(cls, value: frozenset[str]) -> frozenset[str]:
        for origin in value:
            scheme, separator, host = origin.partition("://")
            if not separator or scheme not in {"http", "https"} or not host or "/" in host or "*" in host:
                raise ValueError("allowed origins must be exact, for example https://study.example")
            local = host.split(":")[0] in {"localhost", "127.0.0.1"}
            if scheme == "http" and not local:
                raise ValueError("plain http is accepted for localhost only")
        if not value:
            raise ValueError("at least one allowed origin is required")
        return value

    @property
    def key(self) -> bytes:
        return bytes.fromhex(self.secret_key.get_secret_value())


def from_environment() -> Settings:
    env = os.environ
    values: dict[str, object] = {
        "environment": env.get("ASCEND_V5_ENV", "development"),
        "app_dsn": env.get("ASCEND_V5_APP_DSN", ""),
        "secret_key": env.get("ASCEND_V5_SECRET_KEY", ""),
        "allowed_origins": frozenset(
            item.strip() for item in env.get("ASCEND_V5_ALLOWED_ORIGINS", "").split(",") if item.strip()
        ),
    }
    if storage := env.get("ASCEND_V5_STORAGE_DIR"):
        values["storage_dir"] = (ROOT / storage).resolve()
    if dist := env.get("ASCEND_V5_WEB_DIST"):
        values["web_dist"] = (ROOT / dist).resolve()
    return Settings.model_validate(values)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return from_environment()
