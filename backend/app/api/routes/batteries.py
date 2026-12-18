from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.battery import BatteryCreate, BatteryResponse
from app.services.battery_service import BatteryService

router = APIRouter(
    prefix="/batteries",
    tags=["Batteries"]
)


@router.post("/", response_model=BatteryResponse, status_code=201)
def create_battery(
    battery_data: BatteryCreate,
    db: Session = Depends(get_db)
):
    return BatteryService.create_battery(db, battery_data)


@router.get("/", response_model=list[BatteryResponse])
def get_batteries(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db)
):
    return BatteryService.get_batteries(db, skip, limit)


@router.get("/vehicle/{vehicle_id}", response_model=list[BatteryResponse])
def get_vehicle_batteries(
    vehicle_id: int,
    db: Session = Depends(get_db)
):
    return BatteryService.get_vehicle_batteries(db, vehicle_id)


@router.get("/{battery_id}", response_model=BatteryResponse)
def get_battery(
    battery_id: int,
    db: Session = Depends(get_db)
):
    return BatteryService.get_battery(db, battery_id)
