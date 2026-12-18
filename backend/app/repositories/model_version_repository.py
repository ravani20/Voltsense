from sqlalchemy.orm import Session

from app.models.model_version import ModelVersion
from app.schemas.model_version import ModelVersionCreate


class ModelVersionRepository:

    @staticmethod
    def create(db: Session, model_data: ModelVersionCreate):
        model = ModelVersion(**model_data.model_dump())

        db.add(model)
        db.commit()
        db.refresh(model)

        return model

    @staticmethod
    def get_by_id(db: Session, model_id: int):
        return db.query(ModelVersion).filter(
            ModelVersion.id == model_id
        ).first()

    @staticmethod
    def get_by_name_version(
        db: Session,
        model_name: str,
        version: str
    ):
        return db.query(ModelVersion).filter(
            ModelVersion.model_name == model_name,
            ModelVersion.version == version
        ).first()

    @staticmethod
    def get_all(db: Session, skip: int = 0, limit: int = 100):
        return db.query(ModelVersion).order_by(
            ModelVersion.created_at.desc()
        ).offset(skip).limit(limit).all()

    @staticmethod
    def get_active(db: Session):
        return db.query(ModelVersion).filter(
            ModelVersion.is_active.is_(True)
        ).all()

    @staticmethod
    def activate(db: Session, model_id: int):
        try:
            selected_model = db.query(ModelVersion).filter(
                ModelVersion.id == model_id
            ).with_for_update().first()

            if selected_model is None:
                return None

            db.query(ModelVersion).filter(
                ModelVersion.model_name == selected_model.model_name,
                ModelVersion.id != model_id
            ).update(
                {"is_active": False},
                synchronize_session=False
            )

            selected_model.is_active = True

            db.commit()
            db.refresh(selected_model)

            return selected_model

        except Exception:
            db.rollback()
            raise

    @staticmethod
    def count(db: Session):
        return db.query(ModelVersion).count()
