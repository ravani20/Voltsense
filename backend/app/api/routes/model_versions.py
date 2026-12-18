from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.model_version import ModelVersionCreate, ModelVersionResponse
from app.services.model_version_service import ModelVersionService

router = APIRouter(
    prefix="/model-versions",
    tags=["ML Model Versions"]
)


@router.post("/", response_model=ModelVersionResponse, status_code=201)
def create_model_version(
    model_data: ModelVersionCreate,
    db: Session = Depends(get_db)
):
    return ModelVersionService.create_model_version(db, model_data)


@router.get("/", response_model=list[ModelVersionResponse])
def get_model_versions(
    db: Session = Depends(get_db)
):
    return ModelVersionService.get_model_versions(db)


@router.get("/active", response_model=list[ModelVersionResponse])
def get_active_models(
    db: Session = Depends(get_db)
):
    return ModelVersionService.get_active_models(db)


@router.post("/{model_id}/activate", response_model=ModelVersionResponse)
def activate_model(
    model_id: int,
    db: Session = Depends(get_db)
):
    return ModelVersionService.activate_model(db, model_id)


@router.get("/{model_version_id}", response_model=ModelVersionResponse)
def get_model_version(
    model_version_id: int,
    db: Session = Depends(get_db)
):
    return ModelVersionService.get_model_version(db, model_version_id)
