"""Passwords, opaque tokens and signed values. No secret is ever logged or stored in clear."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
from datetime import datetime, timedelta
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

# RFC 9106 second recommended option: 64 MiB, t=3, p=4.
_hasher = PasswordHasher(time_cost=3, memory_cost=64 * 1024, parallelism=4)
_decoy = _hasher.hash(secrets.token_urlsafe(24))

MIN_PASSWORD = 12


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str | None, password: str) -> bool:
    """Spend the same work on unknown accounts so timing does not reveal which identifiers exist."""
    try:
        _hasher.verify(password_hash or _decoy, password)
    except (VerificationError, InvalidHashError):
        return False
    return password_hash is not None


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def keyed_hash(key: bytes, *parts: str) -> bytes:
    """Bucket and lookup keys: identifiers and addresses are never stored in clear."""
    return hmac.new(key, "\x1f".join(parts).encode(), hashlib.sha256).digest()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def issue_csrf(key: bytes, session_token: str | None) -> str:
    """A signed double-submit token bound to the current session, or to 'anonymous' before sign-in."""
    nonce = secrets.token_urlsafe(24)
    return f"{nonce}.{_b64(_csrf_signature(key, nonce, session_token))}"


def verify_csrf(key: bytes, token: str, session_token: str | None) -> bool:
    nonce, separator, signature = token.partition(".")
    if not separator:
        return False
    try:
        given = _unb64(signature)
    except ValueError:
        return False
    return hmac.compare_digest(given, _csrf_signature(key, nonce, session_token))


def _csrf_signature(key: bytes, nonce: str, session_token: str | None) -> bytes:
    binding = token_hash(session_token).hex() if session_token else "anonymous"
    return keyed_hash(key, "csrf", nonce, binding)


def sign_claims(key: bytes, purpose: str, claims: dict[str, Any], now: datetime, ttl: timedelta) -> str:
    """Short-lived confirmation token, used so a consequential action runs only after the user confirms it."""
    body = _b64(
        json.dumps(
            {**claims, "exp": int((now + ttl).timestamp())}, sort_keys=True, ensure_ascii=False
        ).encode()
    )
    return f"{body}.{_b64(keyed_hash(key, 'claims', purpose, body))}"


def read_claims(key: bytes, purpose: str, token: str, now: datetime) -> dict[str, Any] | None:
    body, separator, signature = token.partition(".")
    if not separator:
        return None
    try:
        valid = hmac.compare_digest(_unb64(signature), keyed_hash(key, "claims", purpose, body))
        claims: dict[str, Any] = json.loads(_unb64(body)) if valid else {}
    except ValueError:
        return None
    if not valid or claims.pop("exp", 0) < now.timestamp():
        return None
    return claims
