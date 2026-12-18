from fastapi import APIRouter

from app.services.battery_chemistry_catalog import BATTERY_CHEMISTRIES, BATTERY_TYPES

router = APIRouter(prefix="/catalog", tags=["Battery Catalog"])


@router.get("/battery-chemistries")
def get_battery_chemistries():
    return {
        "items": BATTERY_CHEMISTRIES,
        "note": "Descriptive catalogue only. Validate exact cell specifications and certifications before design or procurement.",
    }


@router.get("/battery-types")
def get_battery_types():
    return {"items": BATTERY_TYPES}
