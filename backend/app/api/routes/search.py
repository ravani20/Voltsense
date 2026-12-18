from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.schemas.search import SearchResponse
from app.services.battery_search_service import BatterySearchService

router = APIRouter(prefix="/search", tags=["Global Search"])


@router.get("/", response_model=SearchResponse)
def global_search(
    q: str = Query(..., min_length=2, max_length=100),
    limit: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
    _current_user=Depends(get_current_user),
):
    return BatterySearchService.search(db, q, limit)
