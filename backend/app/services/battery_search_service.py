from sqlalchemy import String, cast, or_
from sqlalchemy.orm import Session

from app.models.battery import Battery
from app.models.vehicle import Vehicle


def _contains(value: str) -> str:
    # Escape LIKE wildcards so user input is treated as text, not a pattern language.
    return "%" + value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


class BatterySearchService:
    @staticmethod
    def search(db: Session, query: str, limit: int = 20) -> dict:
        normalized = query.strip()
        pattern = _contains(normalized)
        results: list[dict] = []

        battery_rows = (
            db.query(Battery, Vehicle)
            .join(Vehicle, Vehicle.id == Battery.vehicle_id)
            .filter(or_(
                Battery.serial_number.ilike(pattern, escape="\\"),
                Battery.battery_type.ilike(pattern, escape="\\"),
                Battery.chemistry.ilike(pattern, escape="\\"),
                cast(Battery.id, String).ilike(pattern, escape="\\"),
                Vehicle.manufacturer.ilike(pattern, escape="\\"),
                Vehicle.model.ilike(pattern, escape="\\"),
                Vehicle.variant.ilike(pattern, escape="\\"),
            ))
            .order_by(Battery.id.desc())
            .limit(limit)
            .all()
        )

        for battery, vehicle in battery_rows:
            vehicle_name = f"{vehicle.manufacturer} {vehicle.model}".strip()
            serial = battery.serial_number or f"Battery #{battery.id}"
            results.append({
                "entity_type": "battery",
                "id": battery.id,
                "title": f"{serial} · {battery.chemistry}",
                "subtitle": f"{battery.battery_type} · {vehicle_name} · {battery.nominal_capacity_kwh:g} kWh",
                "battery_id": battery.id,
                "vehicle_id": vehicle.id,
                "chemistry": battery.chemistry,
            })

        vehicle_rows = (
            db.query(Vehicle)
            .filter(or_(
                Vehicle.manufacturer.ilike(pattern, escape="\\"),
                Vehicle.model.ilike(pattern, escape="\\"),
                Vehicle.variant.ilike(pattern, escape="\\"),
                cast(Vehicle.id, String).ilike(pattern, escape="\\"),
            ))
            .order_by(Vehicle.id.desc())
            .limit(limit)
            .all()
        )

        for vehicle in vehicle_rows:
            results.append({
                "entity_type": "vehicle",
                "id": vehicle.id,
                "title": f"{vehicle.manufacturer} {vehicle.model}".strip(),
                "subtitle": f"{vehicle.model_year} · {vehicle.battery_capacity_kwh:g} kWh",
                "battery_id": None,
                "vehicle_id": vehicle.id,
                "chemistry": None,
            })

        results = results[:limit]
        return {"query": normalized, "total": len(results), "results": results}
