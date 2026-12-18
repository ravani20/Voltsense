import secrets
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_csrf
from app.core.config import settings
from app.core.csrf import create_csrf_token
from app.core.security import create_access_token, decode_access_token
from app.db.session import get_db
from app.repositories.auth_session_repository import AuthSessionRepository
from app.repositories.login_attempt_repository import LoginAttemptRepository
from app.schemas.auth import CSRFTokenResponse, LoginRequest, RegisterRequest, UserResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication"])


def set_auth_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.AUTH_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(
        key=settings.AUTH_COOKIE_NAME,
        path="/",
        secure=settings.AUTH_COOKIE_SECURE,
        httponly=True,
        samesite=settings.AUTH_COOKIE_SAMESITE,
    )
    response.delete_cookie(
        key="voltsense_csrf",
        path="/",
        secure=settings.AUTH_COOKIE_SECURE,
        httponly=False,
        samesite=settings.AUTH_COOKIE_SAMESITE,
    )
    response.headers["Cache-Control"] = "no-store"


@router.get("/csrf", response_model=CSRFTokenResponse)
def get_csrf_token(response: Response):
    token = create_csrf_token()
    response.set_cookie(
        key="voltsense_csrf",
        value=token,
        httponly=False,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        max_age=3600,
        path="/",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"csrf_token": token}


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(
    registration_data: RegisterRequest,
    db: Session = Depends(get_db),
    _: None = Depends(require_csrf),
):
    return AuthService.register_user(db, registration_data)


@router.post("/login", response_model=UserResponse)
def login(
    login_data: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    _: None = Depends(require_csrf),
):
    ip_address = request.client.host if request.client else "unknown"
    email = str(login_data.email).strip().lower()

    if LoginAttemptRepository.is_rate_limited(db, email, ip_address):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many unsuccessful login attempts. Try again later.",
            headers={"Retry-After": str(settings.AUTH_LOGIN_WINDOW_MINUTES * 60)},
        )

    try:
        user = AuthService.authenticate_user(db, email, login_data.password)
    except HTTPException as exc:
        if exc.status_code == status.HTTP_401_UNAUTHORIZED:
            LoginAttemptRepository.record(db, email, ip_address, succeeded=False)
        raise

    LoginAttemptRepository.record(db, email, ip_address, succeeded=True)

    jti = secrets.token_urlsafe(32)
    token, expires_at = create_access_token(user.id, jti)
    AuthSessionRepository.create(db, user.id, jti, expires_at)
    set_auth_cookie(response, token)
    return user


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    _: None = Depends(require_csrf),
):
    token = request.cookies.get(settings.AUTH_COOKIE_NAME)
    if token:
        payload = decode_access_token(token)
        if payload and payload.get("jti"):
            AuthSessionRepository.revoke(db, payload["jti"])
    clear_auth_cookies(response)
    return {"message": "Logged out successfully."}


@router.post("/logout-all")
def logout_all(
    response: Response,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(require_csrf),
):
    revoked = AuthSessionRepository.revoke_all_for_user(db, current_user.id)
    clear_auth_cookies(response)
    return {"message": "All sessions revoked.", "revoked_sessions": revoked}


@router.get("/me", response_model=UserResponse)
def get_my_account(current_user=Depends(get_current_user)):
    return current_user
