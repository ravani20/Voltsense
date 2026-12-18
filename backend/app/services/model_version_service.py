from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.repositories.model_version_repository import ModelVersionRepository
from app.schemas.model_version import ModelVersionCreate


class ModelVersionService:

    @staticmethod
    def create_model_version(db: Session, model_data: ModelVersionCreate):
        if model_data.accuracy is not None:
            if not 0 <= model_data.accuracy <= 1:
                raise HTTPException(
                    status_code=400,
                    detail="Accuracy must be between 0 and 1"
                )

        if model_data.mae is not None and model_data.mae < 0:
            raise HTTPException(
                status_code=400,
                detail="MAE cannot be negative"
            )

        if model_data.rmse is not None and model_data.rmse < 0:
            raise HTTPException(
                status_code=400,
                detail="RMSE cannot be negative"
            )

        return ModelVersionRepository.create(db, model_data)

    @staticmethod
    def get_model_version(db: Session, model_version_id: int):
        model = ModelVersionRepository.get_by_id(db, model_version_id)

        if model is None:
            raise HTTPException(
                status_code=404,
                detail="Model version not found"
            )

        return model

    @staticmethod
    def get_model_versions(db: Session):
        return ModelVersionRepository.get_all(db)

    @staticmethod
    def get_active_models(db: Session):
        return ModelVersionRepository.get_active(db)

    @staticmethod
    def activate_model(db: Session, model_id: int):
        model = ModelVersionRepository.activate(db, model_id)

        if model is None:
            raise HTTPException(
                status_code=404,
                detail="Model version not found"
            )

        return model

    @staticmethod
    def count_model_versions(db: Session):
        return ModelVersionRepository.count(db)
