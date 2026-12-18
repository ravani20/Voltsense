from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String, func, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class LoginAttempt(Base):
    __tablename__ = "auth_login_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    ip_digest: Mapped[str] = mapped_column(String(64), nullable=False)
    succeeded: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        Index("ix_auth_login_attempts_email_time", "email_digest", "attempted_at"),
        Index("ix_auth_login_attempts_ip_time", "ip_digest", "attempted_at"),
        Index("ix_auth_login_attempts_attempted_at", "attempted_at"),
    )
