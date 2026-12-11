import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.fernet import Fernet, InvalidToken

from app.core.config import get_settings

_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def new_token() -> str:
    return secrets.token_urlsafe(32)


def _encode(payload: dict[str, Any], minutes: int) -> str:
    settings = get_settings()
    now = datetime.now(timezone.utc)
    body = {
        **payload,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=minutes)).timestamp()),
    }
    return jwt.encode(body, settings.secret_key, algorithm="HS256")


def decode_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    try:
        return jwt.decode(token, settings.secret_key, algorithms=["HS256"])
    except jwt.PyJWTError as exc:
        raise ValueError("invalid token") from exc


def create_access_token(*, user_id: UUID, tenant_id: UUID, role: str, via: str) -> str:
    settings = get_settings()
    return _encode(
        {
            "sub": str(user_id),
            "tid": str(tenant_id),
            "role": role,
            "via": via,
            "typ": "access",
        },
        settings.access_token_minutes,
    )


def create_mfa_token(*, user_id: UUID) -> str:
    return _encode({"sub": str(user_id), "typ": "mfa"}, 5)


def encrypt_secret(value: str) -> str:
    settings = get_settings()
    return Fernet(settings.encryption_key.encode("utf-8")).encrypt(value.encode("utf-8")).decode("utf-8")


def decrypt_secret(value: str) -> str:
    settings = get_settings()
    try:
        return Fernet(settings.encryption_key.encode("utf-8")).decrypt(value.encode("utf-8")).decode("utf-8")
    except InvalidToken as exc:
        raise ValueError("cannot decrypt secret") from exc
