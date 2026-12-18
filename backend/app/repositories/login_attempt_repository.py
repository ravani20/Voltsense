import hashlib
import hmac
from datetime import datetime, timedelta, timezone

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.login_attempt import LoginAttempt


def _digest(kind: str, value: str) -> str:
    message = f"{kind}:{value.strip().lower()}".encode("utf-8")
    return hmac.new(settings.AUTH_SECRET_KEY.encode("utf-8"), message, hashlib.sha256).hexdigest()


class LoginAttemptRepository:
    @staticmethod
    def _identifiers(email: str, ip_address: str) -> tuple[str, str]:
        return _digest("email", email), _digest("ip", ip_address or "unknown")

    @staticmethod
    def is_rate_limited(db: Session, email: str, ip_address: str) -> bool:
        email_digest, ip_digest = LoginAttemptRepository._identifiers(email, ip_address)
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=settings.AUTH_LOGIN_WINDOW_MINUTES)

        email_failures = (
            db.query(func.count(LoginAttempt.id))
            .filter(
                LoginAttempt.email_digest == email_digest,
                LoginAttempt.succeeded.is_(False),
                LoginAttempt.attempted_at >= cutoff,
            )
            .scalar()
        ) or 0

        ip_failures = (
            db.query(func.count(LoginAttempt.id))
            .filter(
                LoginAttempt.ip_digest == ip_digest,
                LoginAttempt.succeeded.is_(False),
                LoginAttempt.attempted_at >= cutoff,
            )
            .scalar()
        ) or 0

        return (
            email_failures >= settings.AUTH_LOGIN_MAX_EMAIL_FAILURES
            or ip_failures >= settings.AUTH_LOGIN_MAX_IP_FAILURES
        )

    @staticmethod
    def record(db: Session, email: str, ip_address: str, succeeded: bool) -> None:
        email_digest, ip_digest = LoginAttemptRepository._identifiers(email, ip_address)
        now = datetime.now(timezone.utc)

        # Keep this small operational table bounded without storing raw email/IP values.
        db.query(LoginAttempt).filter(
            LoginAttempt.attempted_at < now - timedelta(days=2)
        ).delete(synchronize_session=False)

        if succeeded:
            db.query(LoginAttempt).filter(
                LoginAttempt.email_digest == email_digest,
                LoginAttempt.succeeded.is_(False),
            ).delete(synchronize_session=False)

        db.add(LoginAttempt(
            email_digest=email_digest,
            ip_digest=ip_digest,
            succeeded=succeeded,
            attempted_at=now,
        ))
        db.commit()
