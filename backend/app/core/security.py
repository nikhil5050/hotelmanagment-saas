import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from app.core.config import settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt(rounds=settings.BCRYPT_ROUNDS)).decode()


def verify_password(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode()[:72], hashed.encode())
    except ValueError:
        return False


# A pre-computed hash so login takes similar time for unknown users (anti user-enumeration timing)
DUMMY_HASH = hash_password("dummy-password-for-timing")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def create_access_token(user_id: str, audience: str) -> str:
    now = utcnow()
    payload = {
        "sub": user_id,
        "aud": audience,  # "owner" | "admin"
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_MINUTES),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm="HS256")


def decode_access_token(token: str, audience: str) -> dict:
    """Raises jwt.PyJWTError on any problem (expired, bad signature, wrong audience/type)."""
    payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=["HS256"], audience=audience)
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("wrong token type")
    return payload


def new_opaque_token() -> str:
    return secrets.token_urlsafe(48)


def hash_token(token: str) -> str:
    # Refresh/reset tokens are high-entropy random strings; keyed SHA-256 is sufficient.
    return hashlib.sha256((settings.JWT_REFRESH_SECRET_KEY + token).encode()).hexdigest()
