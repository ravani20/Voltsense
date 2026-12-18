from datetime import datetime, timezone

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import User


class UserRepository:

    @staticmethod
    def create(db: Session, email: str, password_hash: str, full_name: str | None = None):
        user = User(
            email=email.strip().lower(),
            password_hash=password_hash,
            full_name=full_name
        )

        db.add(user)

        try:
            db.commit()
            db.refresh(user)
            return user

        except IntegrityError:
            db.rollback()
            raise

    @staticmethod
    def get_by_email(db: Session, email: str):
        normalized_email = email.strip().lower()

        return db.query(User).filter(
            func.lower(User.email) == normalized_email
        ).first()

    @staticmethod
    def get_by_id(db: Session, user_id: int):
        return db.query(User).filter(
            User.id == user_id
        ).first()

    @staticmethod
    def update_last_login(db: Session, user: User):
        user.last_login_at = datetime.now(timezone.utc)

        db.commit()
        db.refresh(user)

        return user
