from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.assessment_service import AssessmentService
from app.services.battery_health_service import BatteryHealthService
from app.schemas.assessment import AssessmentCreate, AssessmentResponse

router = APIRouter(
    prefix="/assessments",
    tags=["Assessments"]
)


@router.post("/battery/{battery_id}/calculate", response_model=AssessmentResponse)
def calculate_battery_health(
    battery_id: int,
    db: Session = Depends(get_db)
):
    return BatteryHealthService.assess_battery_health(db, battery_id)


@router.post("/", response_model=AssessmentResponse, status_code=201)
def create_assessment(
    assessment_data: AssessmentCreate,
    db: Session = Depends(get_db)
):
    return AssessmentService.create_assessment(db, assessment_data)


@router.get("/battery/{battery_id}/grade")
def get_battery_grade(
    battery_id: int,
    db: Session = Depends(get_db)
):
    return AssessmentService.get_battery_grade(db, battery_id)


@router.get("/battery/{battery_id}/latest", response_model=AssessmentResponse)
def get_latest_assessment(
    battery_id: int,
    db: Session = Depends(get_db)
):
    return AssessmentService.get_latest_assessment(db, battery_id)


@router.get("/battery/{battery_id}", response_model=list[AssessmentResponse])
def get_battery_assessments(
    battery_id: int,
    db: Session = Depends(get_db)
):
    return AssessmentService.get_battery_assessments(db, battery_id)


@router.get("/{assessment_id}", response_model=AssessmentResponse)
def get_assessment(
    assessment_id: int,
    db: Session = Depends(get_db)
):
    return AssessmentService.get_assessment(db, assessment_id)
