from sqlalchemy.orm import Session

from app.models.prediction import Prediction
from app.schemas.prediction import PredictionCreate


class PredictionRepository:

    @staticmethod
    def create(db: Session, prediction_data: PredictionCreate):
        prediction = Prediction(**prediction_data.model_dump())

        db.add(prediction)
        db.commit()
        db.refresh(prediction)

        return prediction

    @staticmethod
    def get_by_id(db: Session, prediction_id: int):
        return db.query(Prediction).filter(
            Prediction.id == prediction_id
        ).first()

    @staticmethod
    def get_by_battery(
        db: Session,
        battery_id: int,
        skip: int = 0,
        limit: int = 100
    ):
        return db.query(Prediction).filter(
            Prediction.battery_id == battery_id
        ).order_by(
            Prediction.predicted_at.desc()
        ).offset(skip).limit(limit).all()

    @staticmethod
    def get_latest(db: Session, battery_id: int):
        return db.query(Prediction).filter(
            Prediction.battery_id == battery_id
        ).order_by(
            Prediction.predicted_at.desc()
        ).first()

    @staticmethod
    def count(db: Session):
        return db.query(Prediction).count()