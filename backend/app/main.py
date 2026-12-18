from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.api.routes.kit_secondary_intelligence import router as kit_secondary_intelligence_router
from app.api.routes.ml_intelligence import router as ml_intelligence_router
from app.api.routes import (
    health,
    vehicles,
    batteries,
    measurements,
    assessments,
    predictions,
    model_versions,
    analytics,
    ml_models,
    auth,
    inspections,
    search,
    catalog,
)

app = FastAPI(
    title=settings.APP_NAME,
    version="0.1.0",
    description="Used EV battery health and range intelligence platform."
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token", "Accept"],
)

app.include_router(health.router, prefix=settings.API_V1_PREFIX)
app.include_router(vehicles.router, prefix=settings.API_V1_PREFIX)
app.include_router(batteries.router, prefix=settings.API_V1_PREFIX)
app.include_router(measurements.router, prefix=settings.API_V1_PREFIX)
app.include_router(assessments.router, prefix=settings.API_V1_PREFIX)
app.include_router(predictions.router, prefix=settings.API_V1_PREFIX)
app.include_router(model_versions.router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics.router, prefix=settings.API_V1_PREFIX)
app.include_router(ml_models.router, prefix=settings.API_V1_PREFIX)
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(inspections.router, prefix=settings.API_V1_PREFIX)
app.include_router(search.router, prefix=settings.API_V1_PREFIX)
app.include_router(catalog.router, prefix=settings.API_V1_PREFIX)


app.include_router(ml_intelligence_router, prefix=settings.API_V1_PREFIX)

app.include_router(kit_secondary_intelligence_router, prefix=settings.API_V1_PREFIX)

@app.get("/")
def root():
    return {
        "message": "VoltSense API is online",
        "docs": "/docs"
    }



