from sqlalchemy.orm import Session

from app.models.battery import Battery
from app.schemas.battery import BatteryCreate


class BatteryRepository:

    @staticmethod
    def create(db: Session, battery_data: BatteryCreate):
        battery = Battery(**battery_data.model_dump())

        db.add(battery)
        db.commit()
        db.refresh(battery)

        return battery

    @staticmethod
    def get_by_id(db: Session, battery_id: int):
        return db.query(Battery).filter(
            Battery.id == battery_id
        ).first()

    @staticmethod
    def get_by_vehicle(db: Session, vehicle_id: int):
        return db.query(Battery).filter(
            Battery.vehicle_id == vehicle_id
        ).all()

    @staticmethod
    def get_all(db: Session, skip: int = 0, limit: int = 100):
        return db.query(Battery).offset(skip).limit(limit).all()

    @staticmethod
    def delete(db: Session, battery: Battery):
        db.delete(battery)
        db.commit()

    @staticmethod
    def count(db: Session):
        return db.query(Battery).count()