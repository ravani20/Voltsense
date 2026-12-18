import json

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.repositories.battery_repository import BatteryRepository
from app.repositories.prediction_repository import PredictionRepository
from app.schemas.prediction import PredictionCreate
from app.services.range_estimation_engine import calculate_range


class RangeEstimationService:

    @staticmethod
    def estimate_battery_range(
        db: Session,
        battery_id: int,
        state_of_charge: float,
        consumption_kwh_per_100km: float,
        reserve_soc: float = 10.0
    ):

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
            result = calculate_range(
                usable_capacity_kwh=battery.current_capacity_kwh,
                state_of_charge=state_of_charge,
                consumption_kwh_per_100km=consumption_kwh_per_100km,
                reserve_soc=reserve_soc
            )

        except ValueError as error:
            raise HTTPException(
                status_code=400,
                detail=str(error)
            )

        conditions = json.dumps({
            "available_energy_kwh": result["available_energy_kwh"],
            "reserve_soc": reserve_soc,
            "calculation_method": result["calculation_method"],
            "is_ml_prediction": result["is_ml_prediction"]
        })

        prediction_data = PredictionCreate(
            battery_id=battery_id,
            predicted_range_km=result["estimated_range_km"],
            energy_consumption_kwh_per_100km=consumption_kwh_per_100km,
            starting_soc=state_of_charge,
            ending_soc=reserve_soc,
            confidence_score=None,
            prediction_method="energy_consumption_with_reserve",
            conditions=conditions
        )

        return PredictionRepository.create(
            db,
            prediction_data
        )
