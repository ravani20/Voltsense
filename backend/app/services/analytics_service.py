from fastapi import HTTPException
from sqlalchemy.orm import Session
from statistics import mean

from app.repositories.battery_repository import BatteryRepository
from app.repositories.measurement_repository import MeasurementRepository
from app.repositories.assessment_repository import AssessmentRepository
from app.services.analytics_engine import calculate_measurement_analytics


class AnalyticsService:

    @staticmethod
    def get_battery_analytics(db: Session, battery_id: int):

        battery = BatteryRepository.get_by_id(db, battery_id)

        if battery is None:
            raise HTTPException(
                status_code=404,
                detail="Battery not found"
            )

        measurements = MeasurementRepository.get_by_battery(
            db, battery_id, skip=0, limit=10000
        )

        assessments = AssessmentRepository.get_by_battery(
            db, battery_id, skip=0, limit=10000
        )

        measurement_stats = calculate_measurement_analytics(
            measurements
        )

        soh_values = [
            item.state_of_health
            for item in assessments
            if item.state_of_health is not None
        ]

        assessment_stats = {
            "total_assessments": len(assessments),

            "average_state_of_health": (
                round(mean(soh_values), 2)
                if soh_values else None
            ),

            "latest_state_of_health": (
                assessments[0].state_of_health
                if assessments else None
            ),

            "highest_state_of_health": (
                round(max(soh_values), 2)
                if soh_values else None
            ),

            "lowest_state_of_health": (
                round(min(soh_values), 2)
                if soh_values else None
            )
        }

        return {
            "battery_id": battery_id,
            "battery_analytics": measurement_stats,
            "health_analytics": assessment_stats
        }
