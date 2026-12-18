from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.repositories.battery_repository import BatteryRepository
from app.repositories.assessment_repository import AssessmentRepository
from app.schemas.assessment import AssessmentCreate
from app.services.battery_health_engine import calculate_capacity_soh


class BatteryHealthService:

    @staticmethod
    def assess_battery_health(db: Session, battery_id: int):

        battery = BatteryRepository.get_by_id(db, battery_id)

        if battery is None:
            raise HTTPException(
                status_code=404,
                detail="Battery not found"
            )

        if battery.current_capacity_kwh is None:
            raise HTTPException(
                status_code=400,
                detail="Current battery capacity is not available"
            )

        try:
            result = calculate_capacity_soh(
                nominal_capacity_kwh=battery.nominal_capacity_kwh,
                current_capacity_kwh=battery.current_capacity_kwh
            )
        except ValueError as error:
            raise HTTPException(
                status_code=400,
                detail=str(error)
            )

        explanation = (
            f"Capacity-based baseline assessment. "
            f"Nominal capacity: {battery.nominal_capacity_kwh} kWh. "
            f"Current capacity: {battery.current_capacity_kwh} kWh. "
            f"Raw capacity ratio: "
            f"{result['raw_capacity_ratio_percentage']}%. "
            f"Reported SOH: {result['state_of_health']}%. "
            f"Degradation: {result['degradation_percentage']}%. "
            f"Calculation method: {result['calculation_method']}. "
            f"This is a mathematical baseline, not a trained ML prediction."
        )

        assessment_data = AssessmentCreate(
            battery_id=battery_id,
            state_of_health=result["state_of_health"],
            degradation_percentage=result["degradation_percentage"],
            estimated_remaining_cycles=None,
            confidence_score=0.0,
            assessment_method=result["calculation_method"],
            explanation=explanation
        )

        return AssessmentRepository.create(
            db,
            assessment_data
        )
