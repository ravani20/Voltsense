from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import get_current_user, require_csrf
from app.ml.inference.kit_secondary_inference import (
    SecondaryModelError,
    model_info,
    predict_regression,
    score_anomaly,
)

router = APIRouter(prefix="/ml/kit-nmc", tags=["KIT NMC Secondary Research Models"])


class FeatureRequest(BaseModel):
    features: dict[str, Any] = Field(description="Exact feature/value mapping returned by the corresponding model-info endpoint.")
    model_config = ConfigDict(extra="forbid")


def _get_info(name: str):
    try:
        return model_info(name)
    except (SecondaryModelError, FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def _predict(name: str, features: dict[str, Any]):
    try:
        return predict_regression(name, features)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (SecondaryModelError, FileNotFoundError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/multimodal-soh/model")
def multimodal_soh_model_info(_user=Depends(get_current_user)):
    return _get_info("multimodal")


@router.post("/multimodal-soh/predict")
def multimodal_soh_predict(payload: FeatureRequest, _user=Depends(get_current_user), _csrf=Depends(require_csrf)):
    return _predict("multimodal", payload.features)


@router.get("/degradation/model")
def degradation_model_info(_user=Depends(get_current_user)):
    return _get_info("degradation")


@router.post("/degradation/predict")
def degradation_predict(payload: FeatureRequest, _user=Depends(get_current_user), _csrf=Depends(require_csrf)):
    return _predict("degradation", payload.features)


@router.get("/rul/model")
def rul_model_info(_user=Depends(get_current_user)):
    return _get_info("rul")


@router.post("/rul/predict")
def rul_predict(payload: FeatureRequest, _user=Depends(get_current_user), _csrf=Depends(require_csrf)):
    return _predict("rul", payload.features)


@router.get("/operating-anomaly/model")
def anomaly_model_info(_user=Depends(get_current_user)):
    return _get_info("anomaly")


@router.post("/operating-anomaly/score")
def anomaly_score(payload: FeatureRequest, _user=Depends(get_current_user), _csrf=Depends(require_csrf)):
    try:
        return score_anomaly(payload.features)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except (SecondaryModelError, FileNotFoundError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
