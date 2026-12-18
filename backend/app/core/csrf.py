import hashlib
import hmac
import secrets

from app.core.config import settings


def create_csrf_token() -> str:
    nonce = secrets.token_urlsafe(32)
    signature = hmac.new(
        settings.AUTH_SECRET_KEY.encode("utf-8"),
        nonce.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    return f"{nonce}.{signature}"


def verify_csrf_token(token: str) -> bool:
    try:
        nonce, signature = token.rsplit(".", 1)
        expected = hmac.new(
            settings.AUTH_SECRET_KEY.encode("utf-8"),
            nonce.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        return hmac.compare_digest(signature, expected)
    except (ValueError, AttributeError):
        return False
