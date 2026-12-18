from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.measurement import MeasurementCreate, MeasurementResponse
from app.services.measurement_service import MeasurementService

router = APIRouter(
    prefix="/measurements",
    tags=["Measurements"]
)


@router.post("/", response_model=MeasurementResponse, status_code=201)
def create_measurement(
    measurement_data: MeasurementCreate,
    db: Session = Depends(get_db)
):
    return MeasurementService.create_measurement(db, measurement_data)


@router.get("/battery/{battery_id}", response_model=list[MeasurementResponse])
def get_battery_measurements(
    battery_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db)
):
    return MeasurementService.get_battery_measurements(
        db, battery_id, skip, limit
    )


@router.get("/{measurement_id}", response_model=MeasurementResponse)
def get_measurement(
    measurement_id: int,
    db: Session = Depends(get_db)
):
    return MeasurementService.get_measurement(db, measurement_id)
