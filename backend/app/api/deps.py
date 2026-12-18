from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.csrf import verify_csrf_token
from app.core.security import decode_access_token
from app.db.session import get_db
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.user_repository import UserRepository

ALLOWED_BROWSER_ORIGINS = set(settings.CORS_ORIGINS) | {
    "http://localhost:8000",
    "http://127.0.0.1:8000",
}


def require_csrf(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin and origin not in ALLOWED_BROWSER_ORIGINS:
        raise HTTPException(status_code=403, detail="Request origin is not allowed.")

    cookie_token = request.cookies.get("voltsense_csrf")
    header_token = request.headers.get("X-CSRF-Token")
    if (
        not cookie_token
        or not header_token
        or not hmac_compare(cookie_token, header_token)
        or not verify_csrf_token(header_token)
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid or missing CSRF token.",
        )


def hmac_compare(left: str, right: str) -> bool:
    import hmac
    return hmac.compare_digest(left, right)


def get_current_user(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get(settings.AUTH_COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required.")

    payload = decode_access_token(token)
    if payload is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session.")

    try:
        user_id = int(payload["sub"])
        jti = payload["jti"]
    except (KeyError, TypeError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid session.")

    user = UserRepository.get_by_id(db, user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=401, detail="Account is unavailable.")

    session = AuthSessionRepository.get_active(db, user_id, jti)
    if session is None:
        raise HTTPException(status_code=401, detail="Session has expired or been revoked.")

    return user


def get_current_admin(current_user=Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required.")
    return current_user
