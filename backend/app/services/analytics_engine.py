from statistics import mean


def calculate_measurement_analytics(measurements):

    if not measurements:
        return {
            "total_measurements": 0,
            "average_temperature_c": None,
            "minimum_temperature_c": None,
            "maximum_temperature_c": None,
            "average_voltage_v": None,
            "average_current_a": None,
            "average_state_of_charge": None,
            "average_energy_kwh": None,
            "total_energy_kwh": None,
            "average_mileage_km": None,
            "total_mileage_km": None,
            "average_cycle_count": None,
            "latest_recorded_at": None,
            "oldest_recorded_at": None
        }

    temperatures = [item.temperature_c for item in measurements if item.temperature_c is not None]
    voltages = [item.voltage_v for item in measurements if item.voltage_v is not None]
    currents = [item.current_a for item in measurements if item.current_a is not None]
    soc_values = [item.state_of_charge for item in measurements if item.state_of_charge is not None]
    energy_values = [item.energy_kwh for item in measurements if item.energy_kwh is not None]
    mileage_values = [item.mileage_km for item in measurements if item.mileage_km is not None]
    cycle_values = [item.cycle_count for item in measurements if item.cycle_count is not None]
    recorded_dates = [item.recorded_at for item in measurements if item.recorded_at is not None]

    return {
        "total_measurements": len(measurements),
        "average_temperature_c": round(mean(temperatures), 2) if temperatures else None,
        "minimum_temperature_c": round(min(temperatures), 2) if temperatures else None,
        "maximum_temperature_c": round(max(temperatures), 2) if temperatures else None,
        "average_voltage_v": round(mean(voltages), 2) if voltages else None,
        "average_current_a": round(mean(currents), 2) if currents else None,
        "average_state_of_charge": round(mean(soc_values), 2) if soc_values else None,
        "average_energy_kwh": round(mean(energy_values), 2) if energy_values else None,
        "total_energy_kwh": round(sum(energy_values), 2) if energy_values else None,
        "average_mileage_km": round(mean(mileage_values), 2) if mileage_values else None,
        "total_mileage_km": round(sum(mileage_values), 2) if mileage_values else None,
        "average_cycle_count": round(mean(cycle_values), 2) if cycle_values else None,
        "latest_recorded_at": max(recorded_dates) if recorded_dates else None,
        "oldest_recorded_at": min(recorded_dates) if recorded_dates else None
    }
