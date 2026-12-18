from dataclasses import dataclass
from typing import Optional

from sqlalchemy.orm import Session

from app.repositories.model_version_repository import ModelVersionRepository
from app.schemas.model_version import ModelVersionCreate


@dataclass
class ModelInfo:
    name: str
    version: str
    model_type: str
    artifact_path: str
    target: Optional[str] = None
    description: Optional[str] = None


class ModelRegistry:

    def __init__(self):
        self._models = {}

    def register(self, model_info: ModelInfo):

        if not model_info.name or not model_info.version:
            raise ValueError("Model name and version are required.")

        key = (model_info.name, model_info.version)

        if key in self._models:
            raise ValueError("This model version is already registered.")

        self._models[key] = model_info

        return model_info

    def get(self, name: str, version: str):

        key = (name, version)

        if key not in self._models:
            raise KeyError("Requested model version is not registered.")

        return self._models[key]

    def list_models(self):
        return list(self._models.values())

    def remove(self, name: str, version: str):

        key = (name, version)

        if key not in self._models:
            raise KeyError("Requested model version is not registered.")

        return self._models.pop(key)

    @staticmethod
    def register_in_database(
        db: Session,
        model_info: ModelInfo,
        dataset_name: Optional[str] = None
    ):

        existing = ModelVersionRepository.get_by_name_version(
            db,
            model_info.name,
            model_info.version
        )

        if existing is not None:
            raise ValueError(
                "This model version already exists in the database."
            )

        model_data = ModelVersionCreate(
            model_name=model_info.name,
            version=model_info.version,
            model_type=model_info.model_type,
            dataset_name=dataset_name,
            artifact_path=model_info.artifact_path,
            description=model_info.description,
            is_active=False
        )

        return ModelVersionRepository.create(db, model_data)
