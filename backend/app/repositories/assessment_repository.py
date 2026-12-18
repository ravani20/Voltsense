from sqlalchemy.orm import Session

from app.models.assessment import Assessment
from app.schemas.assessment import AssessmentCreate


class AssessmentRepository:

    @staticmethod
    def create(db: Session, assessment_data: AssessmentCreate):
        assessment = Assessment(**assessment_data.model_dump())

        db.add(assessment)
        db.commit()
        db.refresh(assessment)

        return assessment

    @staticmethod
    def get_by_id(db: Session, assessment_id: int):
        return db.query(Assessment).filter(
            Assessment.id == assessment_id
        ).first()

    @staticmethod
    def get_by_battery(
        db: Session,
        battery_id: int,
        skip: int = 0,
        limit: int = 100
    ):
        return db.query(Assessment).filter(
            Assessment.battery_id == battery_id
        ).order_by(
            Assessment.assessed_at.desc(),
            Assessment.id.desc()
        ).offset(skip).limit(limit).all()

    @staticmethod
    def get_latest(db: Session, battery_id: int):
        return db.query(Assessment).filter(
            Assessment.battery_id == battery_id
        ).order_by(
            Assessment.assessed_at.desc(),
            Assessment.id.desc()
        ).first()

    @staticmethod
    def count(db: Session):
        return db.query(Assessment).count()
