from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.repositories.assessment_repository import AssessmentRepository
from app.repositories.battery_repository import BatteryRepository
from app.schemas.assessment import AssessmentCreate
from app.services.battery_grading_engine import calculate_battery_grade


class AssessmentService:

    @staticmethod
    def create_assessment(db: Session, assessment_data: AssessmentCreate):
        battery = BatteryRepository.get_by_id(
            db, assessment_data.battery_id
        )

        if battery is None:
            raise HTTPException(
                status_code=404,
                detail="Associated battery not found"
            )

        if not 0 <= assessment_data.state_of_health <= 100:
            raise HTTPException(
                status_code=400,
                detail="State of health must be between 0 and 100"
            )

        if not 0 <= assessment_data.degradation_percentage <= 100:
            raise HTTPException(
                status_code=400,
                detail="Degradation percentage must be between 0 and 100"
            )

        if (
            assessment_data.confidence_score is not None
            and not 0 <= assessment_data.confidence_score <= 1
        ):
            raise HTTPException(
                status_code=400,
                detail="Confidence score must be between 0 and 1"
            )

        return AssessmentRepository.create(db, assessment_data)

    @staticmethod
    def get_assessment(db: Session, assessment_id: int):
        assessment = AssessmentRepository.get_by_id(db, assessment_id)

        if assessment is None:
            raise HTTPException(
                status_code=404,
                detail="Assessment not found"
            )

        return assessment

    @staticmethod
    def get_battery_assessments(db: Session, battery_id: int):
        battery = BatteryRepository.get_by_id(db, battery_id)

        if battery is None:
            raise HTTPException(
                status_code=404,
                detail="Battery not found"
            )

        return AssessmentRepository.get_by_battery(db, battery_id)

    @staticmethod
    def get_latest_assessment(db: Session, battery_id: int):
        battery = BatteryRepository.get_by_id(db, battery_id)

        if battery is None:
            raise HTTPException(
                status_code=404,
                detail="Battery not found"
            )

        assessment = AssessmentRepository.get_latest(db, battery_id)

        if assessment is None:
            raise HTTPException(
                status_code=404,
                detail="No assessment found for this battery"
            )

        return assessment

    @staticmethod
    def get_battery_grade(db: Session, battery_id: int):
        assessment = AssessmentService.get_latest_assessment(
            db, battery_id
        )

        grade_result = calculate_battery_grade(
            assessment.state_of_health
        )

        return {
            "battery_id": battery_id,
            **grade_result,
            "degradation_percentage": assessment.degradation_percentage,
            "estimated_remaining_cycles": assessment.estimated_remaining_cycles,
            "confidence_score": assessment.confidence_score,
            "assessment_method": assessment.assessment_method,
            "assessed_at": assessment.assessed_at
        }

    @staticmethod
    def count_assessments(db: Session):
        return AssessmentRepository.count(db)
