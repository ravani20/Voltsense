from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.ml.registry.model_registry import ModelRegistry, ModelInfo
from app.repositories.model_version_repository import ModelVersionRepository
from app.schemas.model_version import ModelVersionCreate, ModelVersionResponse

router = APIRouter(
    prefix="/ml",
    tags=["ML Intelligence"]
)


@router.post("/models/register", response_model=ModelVersionResponse, status_code=201)
def register_ml_model(
    model_data: ModelVersionCreate,
    db: Session = Depends(get_db)
):
    model_info = ModelInfo(
        name=model_data.model_name,
        version=model_data.version,
        model_type=model_data.model_type,
        artifact_path=model_data.artifact_path or "",
        description=model_data.description
    )

    try:
        return ModelRegistry.register_in_database(
            db,
            model_info,
            model_data.dataset_name
        )
    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        )


@router.get("/models", response_model=list[ModelVersionResponse])
def list_ml_models(db: Session = Depends(get_db)):
    return ModelVersionRepository.get_all(db)


@router.get("/models/{model_id}", response_model=ModelVersionResponse)
def get_ml_model(
    model_id: int,
    db: Session = Depends(get_db)
):
    model = ModelVersionRepository.get_by_id(db, model_id)

    if model is None:
        raise HTTPException(
            status_code=404,
            detail="Model version not found"
        )

    return model
