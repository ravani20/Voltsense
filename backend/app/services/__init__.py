def calculate_range(
    usable_capacity_kwh: float,
    state_of_charge: float,
    consumption_kwh_per_100km: float,
    reserve_soc: float = 10.0
):
    """
    Estimate remaining driving range while preserving
    a configurable battery reserve.

    This is a baseline calculation, not an ML prediction.
    """

    if usable_capacity_kwh <= 0:
        raise ValueError(
            "Usable battery capacity must be greater than zero."
        )

    if not 0 <= state_of_charge <= 100:
        raise ValueError(
            "State of charge must be between 0 and 100."
        )

    if consumption_kwh_per_100km <= 0:
        raise ValueError(
            "Energy consumption must be greater than zero."
        )

    if not 0 <= reserve_soc < 100:
        raise ValueError(
            "Reserve SOC must be between 0 and less than 100."
        )

    if state_of_charge <= reserve_soc:
        available_energy = 0.0
    else:
        available_energy = (
            usable_capacity_kwh
            * (state_of_charge - reserve_soc)
            / 100
        )

    estimated_range = (
        available_energy
        / consumption_kwh_per_100km
    ) * 100

    return {
        "available_energy_kwh": round(available_energy, 2),
        "estimated_range_km": round(estimated_range, 2),
        "energy_consumption_kwh_per_100km": consumption_kwh_per_100km,
        "starting_soc": state_of_charge,
        "reserve_soc": reserve_soc,
        "calculation_method": "energy_consumption_with_reserve",
        "is_ml_prediction": False
    }