from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.repositories.prediction_repository import PredictionRepository
from app.repositories.battery_repository import BatteryRepository
from app.schemas.prediction import PredictionCreate


class PredictionService:

    @staticmethod
    def create_prediction(db: Session, prediction_data: PredictionCreate):
        battery = BatteryRepository.get_by_id(
            db, prediction_data.battery_id
        )

        if battery is None:
            raise HTTPException(
                status_code=404,
                detail="Associated battery not found"
            )

        return PredictionRepository.create(db, prediction_data)

    @staticmethod
    def get_prediction(db: Session, prediction_id: int):
        prediction = PredictionRepository.get_by_id(db, prediction_id)

        if prediction is None:
            raise HTTPException(
                status_code=404,
                detail="Prediction not found"
            )

        return prediction

    @staticmethod
    def get_battery_predictions(db: Session, battery_id: int):
        battery = BatteryRepository.get_by_id(db, battery_id)

        if battery is None:
            raise HTTPException(
                status_code=404,
                detail="Battery not found"
            )

        return PredictionRepository.get_by_battery(db, battery_id)

    @staticmethod
    def get_latest_prediction(db: Session, battery_id: int):
        battery = BatteryRepository.get_by_id(db, battery_id)

        if battery is None:
            raise HTTPException(
                status_code=404,
                detail="Battery not found"
            )

        prediction = PredictionRepository.get_latest(db, battery_id)

        if prediction is None:
            raise HTTPException(
                status_code=404,
                detail="No prediction found for this battery"
            )

        return prediction

    @staticmethod
    def count_predictions(db: Session):
        return PredictionRepository.count(db)
