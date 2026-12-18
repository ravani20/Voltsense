from sqlalchemy.orm import Session

from app.models.measurement import Measurement
from app.schemas.measurement import MeasurementCreate


class MeasurementRepository:

    @staticmethod
    def create(db: Session, measurement_data: MeasurementCreate):
        measurement = Measurement(**measurement_data.model_dump())

        db.add(measurement)
        db.commit()
        db.refresh(measurement)

        return measurement

    @staticmethod
    def get_by_id(db: Session, measurement_id: int):
        return db.query(Measurement).filter(
            Measurement.id == measurement_id
        ).first()

    @staticmethod
    def get_by_battery(
        db: Session,
        battery_id: int,
        skip: int = 0,
        limit: int = 100
    ):
        return db.query(Measurement).filter(
            Measurement.battery_id == battery_id
        ).order_by(
            Measurement.recorded_at.desc()
        ).offset(skip).limit(limit).all()

    @staticmethod
    def count_by_battery(db: Session, battery_id: int):
        return db.query(Measurement).filter(
            Measurement.battery_id == battery_id
        ).count()