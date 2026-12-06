from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.pagination import build_page
from app.database import get_db
from app.models.activity import Activity
from app.schemas.activity import ActivityRead

router = APIRouter(prefix="/activity", tags=["activity"], dependencies=[Depends(get_current_user)])


@router.get("", response_model=dict)
def list_activity(
    db: Annotated[Session, Depends(get_db)],
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    query = db.query(Activity)
    total = query.count()
    rows = query.order_by(Activity.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return build_page([ActivityRead.model_validate(a) for a in rows], total, page, page_size)
