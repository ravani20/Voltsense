from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.prediction_service import PredictionService
from app.services.range_estimation_service import RangeEstimationService
from app.schemas.prediction import PredictionCreate, PredictionResponse

router = APIRouter(
    prefix="/predictions",
    tags=["Predictions"]
)


@router.post("/battery/{battery_id}/calculate", response_model=PredictionResponse)
def calculate_battery_range(
    battery_id: int,
    state_of_charge: float = Query(..., ge=0, le=100),
    consumption_kwh_per_100km: float = Query(..., gt=0),
    reserve_soc: float = Query(10.0, ge=0, lt=100),
    db: Session = Depends(get_db)
):
    return RangeEstimationService.estimate_battery_range(
        db=db,
        battery_id=battery_id,
        state_of_charge=state_of_charge,
        consumption_kwh_per_100km=consumption_kwh_per_100km,
        reserve_soc=reserve_soc
    )


@router.post("/", response_model=PredictionResponse, status_code=201)
def create_prediction(
    prediction_data: PredictionCreate,
    db: Session = Depends(get_db)
):
    return PredictionService.create_prediction(db, prediction_data)


@router.get("/battery/{battery_id}/latest", response_model=PredictionResponse)
def get_latest_prediction(
    battery_id: int,
    db: Session = Depends(get_db)
):
    return PredictionService.get_latest_prediction(db, battery_id)


@router.get("/battery/{battery_id}", response_model=list[PredictionResponse])
def get_battery_predictions(
    battery_id: int,
    db: Session = Depends(get_db)
):
    return PredictionService.get_battery_predictions(db, battery_id)


@router.get("/{prediction_id}", response_model=PredictionResponse)
def get_prediction(
    prediction_id: int,
    db: Session = Depends(get_db)
):
    return PredictionService.get_prediction(db, prediction_id)
