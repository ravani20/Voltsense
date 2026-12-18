from datetime import datetime

from pydantic import BaseModel


class MeasurementAnalytics(BaseModel):
    total_measurements: int

    average_temperature_c: float | None = None
    minimum_temperature_c: float | None = None
    maximum_temperature_c: float | None = None

    average_voltage_v: float | None = None
    average_current_a: float | None = None
    average_state_of_charge: float | None = None

    average_energy_kwh: float | None = None
    total_energy_kwh: float | None = None

    average_mileage_km: float | None = None
    total_mileage_km: float | None = None

    average_cycle_count: float | None = None

    latest_recorded_at: datetime | None = None
    oldest_recorded_at: datetime | None = None


class HealthAnalytics(BaseModel):
    total_assessments: int

    average_state_of_health: float | None = None
    latest_state_of_health: float | None = None
    highest_state_of_health: float | None = None
    lowest_state_of_health: float | None = None


class BatteryAnalyticsResponse(BaseModel):
    battery_id: int
    battery_analytics: MeasurementAnalytics
    health_analytics: HealthAnalytics
