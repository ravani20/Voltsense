from datetime import datetime, timedelta, timezone

import jwt
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash, exceptions

from app.core.config import settings

password_hasher = PasswordHash.recommended()
JWT_ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    try:
        return password_hasher.verify(plain_password, hashed_password)
    except (exceptions.UnknownHashError, exceptions.HashVerificationError):
        return False


def create_access_token(user_id: int, jti: str) -> tuple[str, datetime]:
    """Create a short-lived access token tied to a server-side session."""
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload = {
        "sub": str(user_id),
        "jti": jti,
        "iat": now,
        "exp": expires_at,
        "type": "access",
    }
    token = jwt.encode(payload, settings.AUTH_SECRET_KEY, algorithm=JWT_ALGORITHM)
    return token, expires_at


def decode_access_token(token: str) -> dict | None:
    try:
        payload = jwt.decode(
            token,
            settings.AUTH_SECRET_KEY,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "jti", "iat", "exp", "type"]},
        )
        if payload.get("type") != "access":
            return None
        if not isinstance(payload.get("jti"), str) or not payload["jti"]:
            return None
        return payload
    except InvalidTokenError:
        return None
