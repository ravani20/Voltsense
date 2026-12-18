from sqlalchemy.orm import Session

from app.models.vehicle import Vehicle
from app.schemas.vehicle import VehicleCreate


class VehicleRepository:

    @staticmethod
    def create(db: Session, vehicle_data: VehicleCreate):
        vehicle = Vehicle(**vehicle_data.model_dump())

        db.add(vehicle)
        db.commit()
        db.refresh(vehicle)

        return vehicle

    @staticmethod
    def get_by_id(db: Session, vehicle_id: int):
        return db.query(Vehicle).filter(
            Vehicle.id == vehicle_id
        ).first()

    @staticmethod
    def get_all(db: Session, skip: int = 0, limit: int = 100):
        return db.query(Vehicle).offset(skip).limit(limit).all()

    @staticmethod
    def delete(db: Session, vehicle: Vehicle):
        db.delete(vehicle)
        db.commit()

    @staticmethod
    def count(db: Session):
        return db.query(Vehicle).count()