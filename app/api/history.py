"""Publish history resource — owns GET /publish/history."""
from fastapi import APIRouter, Depends, Query
from typing import Optional
from sqlalchemy.orm import Session
from app.db.session import get_db

router = APIRouter()

@router.get("/publish/history")
def publish_history(variantId: Optional[str] = None, slotId: Optional[str] = None, platform: Optional[str] = None, limit: int = Query(100, ge=1, le=1000), db: Session = Depends(get_db)):
    from app.scheduler.history import get_history
    rows = get_history(db, variant_id=variantId, slot_id=slotId, platform=platform, limit=limit)
    return rows
