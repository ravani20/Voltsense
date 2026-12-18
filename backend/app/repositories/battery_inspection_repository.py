from sqlalchemy.orm import Session

from app.models.battery_inspection import BatteryInspection
from app.schemas.inspection import InspectionCreate


class BatteryInspectionRepository:
    @staticmethod
    def create(
        db: Session,
        inspection_data: InspectionCreate,
        inspector_user_id: int | None,
    ) -> BatteryInspection:
        values = inspection_data.model_dump()
        if values.get("inspected_at") is None:
            values.pop("inspected_at", None)
        record = BatteryInspection(**values, inspector_user_id=inspector_user_id)
        db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def get_by_id(db: Session, inspection_id: int) -> BatteryInspection | None:
        return db.query(BatteryInspection).filter(
            BatteryInspection.id == inspection_id
        ).first()

    @staticmethod
    def get_by_battery(
        db: Session, battery_id: int, skip: int = 0, limit: int = 50
    ) -> list[BatteryInspection]:
        return (
            db.query(BatteryInspection)
            .filter(BatteryInspection.battery_id == battery_id)
            .order_by(BatteryInspection.inspected_at.desc(), BatteryInspection.id.desc())
            .offset(skip)
            .limit(limit)
            .all()
        )
