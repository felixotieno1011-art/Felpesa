"""Password hashing and JWT helpers."""
from datetime import UTC, datetime, timedelta
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import get_settings

settings = get_settings()

# bcrypt cost 12 = ~250ms per hash. Slow enough to make brute force expensive,
# fast enough to not feel broken in dev. Standard for a wallet service.
import os as _os

# Tests set BCRYPT_ROUNDS=4 for speed. Unset (prod, dev) keeps the default cost of 12.
pwd_context = CryptContext(
    schemes=["bcrypt"], deprecated="auto",
    bcrypt__rounds=int(_os.environ.get("BCRYPT_ROUNDS", "12")),
)


def hash_password(plain: str) -> str:
    return pwd_context.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def create_access_token(subject: str, role: str, sid: str | None = None) -> str:
    """JWT access token. `sub` = user id, `role` = claims for authz."""
    now = datetime.now(UTC)
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.access_token_ttl_min)).timestamp()),
        "type": "access",
    }
    if sid:
        payload["sid"] = sid
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(token: str) -> dict[str, Any]:
    """Raise JWTError on any invalid/malformed/expired token."""
    return jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
