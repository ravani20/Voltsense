from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.repositories.vehicle_repository import VehicleRepository
from app.schemas.vehicle import VehicleCreate


class VehicleService:

    @staticmethod
    def create_vehicle(db: Session, vehicle_data: VehicleCreate):
        return VehicleRepository.create(db, vehicle_data)

    @staticmethod
    def get_vehicle(db: Session, vehicle_id: int):
        vehicle = VehicleRepository.get_by_id(db, vehicle_id)

        if vehicle is None:
            raise HTTPException(
                status_code=404,
                detail="Vehicle not found"
            )

        return vehicle

    @staticmethod
    def get_vehicles(db: Session, skip: int = 0, limit: int = 100):
        return VehicleRepository.get_all(db, skip, limit)

    @staticmethod
    def delete_vehicle(db: Session, vehicle_id: int):
        vehicle = VehicleRepository.get_by_id(db, vehicle_id)

        if vehicle is None:
            raise HTTPException(
                status_code=404,
                detail="Vehicle not found"
            )

        VehicleRepository.delete(db, vehicle)

        return {"message": "Vehicle deleted successfully"}

    @staticmethod
    def count_vehicles(db: Session):
        return VehicleRepository.count(db)