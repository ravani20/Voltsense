from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import get_current_user, require_csrf
from app.ml.inference.kit_nmc_inference import (
    KitModelError,
    get_kit_nmc_model_info,
    predict_kit_nmc_soh,
)

router = APIRouter(prefix="/ml/kit-nmc", tags=["KIT NMC Research Model"])


class KitSohPredictRequest(BaseModel):
    features: dict[str, Any] = Field(
        description="Exact feature-name/value mapping returned by GET /soh/model."
    )

    model_config = ConfigDict(extra="forbid")


@router.get("/soh/model")
def kit_nmc_soh_model_info(_current_user=Depends(get_current_user)):
    try:
        return get_kit_nmc_model_info()
    except (KitModelError, FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/soh/predict")
def predict_kit_nmc_soh_route(
    payload: KitSohPredictRequest,
    _current_user=Depends(get_current_user),
    _csrf=Depends(require_csrf),
):
    try:
        return predict_kit_nmc_soh(payload.features)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (KitModelError, FileNotFoundError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
