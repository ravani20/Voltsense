def calculate_capacity_soh(
    nominal_capacity_kwh: float,
    current_capacity_kwh: float
):
    """
    Calculate battery State of Health using the capacity ratio.

    The result is capped at 100% because this baseline
    represents degradation relative to nominal capacity.

    This is not an ML prediction.
    """

    if nominal_capacity_kwh <= 0:
        raise ValueError(
            "Nominal battery capacity must be greater than zero."
        )

    if current_capacity_kwh < 0:
        raise ValueError(
            "Current battery capacity cannot be negative."
        )

    raw_soh = (
        current_capacity_kwh / nominal_capacity_kwh
    ) * 100

    soh = min(raw_soh, 100.0)
    degradation = 100.0 - soh

    return {
        "state_of_health": round(soh, 2),
        "degradation_percentage": round(degradation, 2),
        "raw_capacity_ratio_percentage": round(raw_soh, 2),
        "calculation_method": "capacity_ratio_capped",
        "is_ml_prediction": False
    }
