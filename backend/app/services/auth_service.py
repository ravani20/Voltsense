from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterRequest
from app.core.security import hash_password, verify_password


class AuthService:

    @staticmethod
    def register_user(db: Session, registration_data: RegisterRequest):

        email = str(registration_data.email).strip().lower()

        existing_user = UserRepository.get_by_email(db, email)

        if existing_user is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists."
            )

        password_hash = hash_password(registration_data.password)

        try:
            user = UserRepository.create(
                db=db,
                email=email,
                password_hash=password_hash,
                full_name=registration_data.full_name
            )

        except IntegrityError:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An account with this email already exists."
            )

        return user

    @staticmethod
    def authenticate_user(
        db: Session,
        email: str,
        password: str
    ):

        user = UserRepository.get_by_email(db, email)

        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password."
            )

        if not verify_password(password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password."
            )

        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password."
            )

        UserRepository.update_last_login(db, user)

        return user

    @staticmethod
    def get_user_by_id(db: Session, user_id: int):

        user = UserRepository.get_by_id(db, user_id)

        if user is None or not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required."
            )

        return user
