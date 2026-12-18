from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.analytics_service import AnalyticsService

router = APIRouter(
    prefix="/analytics",
    tags=["Analytics"]
)


@router.get("/battery/{battery_id}")
def get_battery_analytics(
    battery_id: int,
    db: Session = Depends(get_db)
):
    return AnalyticsService.get_battery_analytics(
        db,
        battery_id
    )
