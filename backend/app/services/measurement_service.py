
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.repositories.measurement_repository import MeasurementRepository
from app.repositories.battery_repository import BatteryRepository
from app.schemas.measurement import MeasurementCreate


class MeasurementService:

    @staticmethod
    def create_measurement(db: Session, measurement_data: MeasurementCreate):
        battery = BatteryRepository.get_by_id(
            db, measurement_data.battery_id
        )

        if battery is None:
            raise HTTPException(
                status_code=404,
                detail="Associated battery not found"
            )

        if measurement_data.temperature_c is not None:
            if not -50 <= measurement_data.temperature_c <= 150:
                raise HTTPException(
                    status_code=400,
                    detail="Temperature reading is outside the accepted range"
                )

        if measurement_data.state_of_charge is not None:
            if not 0 <= measurement_data.state_of_charge <= 100:
                raise HTTPException(
                    status_code=400,
                    detail="State of charge must be between 0 and 100"
                )

        if measurement_data.voltage_v is not None and measurement_data.voltage_v < 0:
            raise HTTPException(
                status_code=400,
                detail="Voltage cannot be negative"
            )

        return MeasurementRepository.create(db, measurement_data)

    @staticmethod
    def get_measurement(db: Session, measurement_id: int):
        measurement = MeasurementRepository.get_by_id(db, measurement_id)

        if measurement is None:
            raise HTTPException(
                status_code=404,
                detail="Measurement not found"
            )

        return measurement

    @staticmethod
    def get_battery_measurements(
        db: Session,
        battery_id: int,
        skip: int = 0,
        limit: int = 100
    ):
        battery = BatteryRepository.get_by_id(db, battery_id)

        if battery is None:
            raise HTTPException(
                status_code=404,
                detail="Battery not found"
            )

        return MeasurementRepository.get_by_battery(
            db, battery_id, skip, limit
        )

    @staticmethod
    def count_measurements(db: Session, battery_id: int):
        battery = BatteryRepository.get_by_id(db, battery_id)

        if battery is None:
            raise HTTPException(
                status_code=404,
                detail="Battery not found"
            )

        return MeasurementRepository.count_by_battery(db, battery_id)
