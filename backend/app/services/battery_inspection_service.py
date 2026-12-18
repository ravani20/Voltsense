from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.repositories.battery_inspection_repository import BatteryInspectionRepository
from app.repositories.battery_repository import BatteryRepository
from app.schemas.inspection import InspectionCreate


class BatteryInspectionService:
    @staticmethod
    def create_inspection(
        db: Session, inspection_data: InspectionCreate, inspector_user_id: int
    ):
        battery = BatteryRepository.get_by_id(db, inspection_data.battery_id)
        if battery is None:
            raise HTTPException(status_code=404, detail="Battery not found")

        title = inspection_data.title.strip()
        if not title:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Inspection title cannot be blank.",
            )
        if inspection_data.status == "passed" and inspection_data.severity == "critical":
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="A critical-severity inspection cannot be marked passed.",
            )

        normalized = inspection_data.model_copy(update={"title": title})
        return BatteryInspectionRepository.create(db, normalized, inspector_user_id)

    @staticmethod
    def get_inspection(db: Session, inspection_id: int):
        record = BatteryInspectionRepository.get_by_id(db, inspection_id)
        if record is None:
            raise HTTPException(status_code=404, detail="Inspection not found")
        return record

    @staticmethod
    def get_battery_inspections(
        db: Session, battery_id: int, skip: int = 0, limit: int = 50
    ):
        if BatteryRepository.get_by_id(db, battery_id) is None:
            raise HTTPException(status_code=404, detail="Battery not found")
        return BatteryInspectionRepository.get_by_battery(db, battery_id, skip, limit)
