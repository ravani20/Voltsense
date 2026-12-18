from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_csrf
from app.db.session import get_db
from app.schemas.inspection import InspectionCreate, InspectionResponse
from app.services.battery_inspection_service import BatteryInspectionService

router = APIRouter(prefix="/inspections", tags=["Battery Inspections"])


@router.post(
    "/",
    response_model=InspectionResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_inspection(
    inspection_data: InspectionCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return BatteryInspectionService.create_inspection(
        db, inspection_data, current_user.id
    )


@router.get("/battery/{battery_id}", response_model=list[InspectionResponse])
def get_battery_inspections(
    battery_id: int,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
    _current_user=Depends(get_current_user),
):
    return BatteryInspectionService.get_battery_inspections(db, battery_id, skip, limit)


@router.get("/{inspection_id}", response_model=InspectionResponse)
def get_inspection(
    inspection_id: int,
    db: Session = Depends(get_db),
    _current_user=Depends(get_current_user),
):
    return BatteryInspectionService.get_inspection(db, inspection_id)
