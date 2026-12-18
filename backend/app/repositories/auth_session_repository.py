from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.auth_session import AuthSession


class AuthSessionRepository:
    @staticmethod
    def create(db: Session, user_id: int, jti: str, expires_at: datetime) -> AuthSession:
        session = AuthSession(user_id=user_id, jti=jti, expires_at=expires_at)
        db.add(session)
        db.commit()
        db.refresh(session)
        return session

    @staticmethod
    def get_active(db: Session, user_id: int, jti: str) -> AuthSession | None:
        now = datetime.now(timezone.utc)
        return (
            db.query(AuthSession)
            .filter(
                AuthSession.user_id == user_id,
                AuthSession.jti == jti,
                AuthSession.revoked_at.is_(None),
                AuthSession.expires_at > now,
            )
            .first()
        )

    @staticmethod
    def revoke(db: Session, jti: str, user_id: int | None = None) -> bool:
        query = db.query(AuthSession).filter(AuthSession.jti == jti)
        if user_id is not None:
            query = query.filter(AuthSession.user_id == user_id)
        session = query.first()
        if session is None or session.revoked_at is not None:
            return False
        session.revoked_at = datetime.now(timezone.utc)
        db.commit()
        return True

    @staticmethod
    def revoke_all_for_user(db: Session, user_id: int) -> int:
        now = datetime.now(timezone.utc)
        count = (
            db.query(AuthSession)
            .filter(AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None))
            .update({AuthSession.revoked_at: now}, synchronize_session=False)
        )
        db.commit()
        return int(count)
