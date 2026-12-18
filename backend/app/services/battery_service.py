from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.repositories.battery_repository import BatteryRepository
from app.repositories.vehicle_repository import VehicleRepository
from app.schemas.battery import BatteryCreate


class BatteryService:

    @staticmethod
    def create_battery(db: Session, battery_data: BatteryCreate):
        vehicle = VehicleRepository.get_by_id(
            db, battery_data.vehicle_id
        )

        if vehicle is None:
            raise HTTPException(
                status_code=404,
                detail="Associated vehicle not found"
            )

        if (
            battery_data.current_capacity_kwh is not None
            and battery_data.current_capacity_kwh > battery_data.nominal_capacity_kwh
        ):
            raise HTTPException(
                status_code=400,
                detail="Current capacity cannot exceed nominal capacity"
            )

        return BatteryRepository.create(db, battery_data)

    @staticmethod
    def get_battery(db: Session, battery_id: int):
        battery = BatteryRepository.get_by_id(db, battery_id)

        if battery is None:
            raise HTTPException(
                status_code=404,
                detail="Battery not found"
            )

        return battery

    @staticmethod
    def get_vehicle_batteries(db: Session, vehicle_id: int):
        vehicle = VehicleRepository.get_by_id(db, vehicle_id)

        if vehicle is None:
            raise HTTPException(
                status_code=404,
                detail="Vehicle not found"
            )

        return BatteryRepository.get_by_vehicle(db, vehicle_id)

    @staticmethod
    def get_batteries(db: Session, skip: int = 0, limit: int = 100):
        return BatteryRepository.get_all(db, skip, limit)

    @staticmethod
    def count_batteries(db: Session):
        return BatteryRepository.count(db)