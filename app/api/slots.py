"""Slots resource — owns POST /slots and GET /slots."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from datetime import datetime, timezone
import uuid
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import Slot, Variant

router = APIRouter()

class SlotCreate(BaseModel):
    variantId: str
    scheduledAt: datetime

def _gen_id() -> str:
    return str(uuid.uuid4())

@router.post("/slots", status_code=201)
def create_slot(body: SlotCreate, db: Session = Depends(get_db)):
    v = db.get(Variant, body.variantId)
    if not v:
        raise HTTPException(status_code=404, detail="Variant not found")
    if v.status != "approved":
        raise HTTPException(status_code=400, detail={"violatedRule": "STATUS", "message": "Only approved variants can be scheduled"})
    scheduled_at = body.scheduledAt
    if scheduled_at.tzinfo is None:
        scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)
    slot = Slot(id=_gen_id(), variantId=body.variantId, scheduledAt=scheduled_at, status="pending")
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return {"id": slot.id, "variantId": slot.variantId, "scheduledAt": slot.scheduledAt, "status": slot.status}

@router.get("/slots")
def list_slots(variantId: str | None = None, status: str | None = None, db: Session = Depends(get_db)):
    q = db.query(Slot)
    if variantId:
        q = q.filter(Slot.variantId == variantId)
    if status:
        q = q.filter(Slot.status == status)
    slots = q.order_by(Slot.scheduledAt.asc()).all()
    return [{"id": s.id, "variantId": s.variantId, "scheduledAt": s.scheduledAt, "status": s.status} for s in slots]
