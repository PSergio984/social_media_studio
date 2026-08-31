"""Shared helpers — fixes Repeated Switches smell (ensure_draft)."""
from fastapi import HTTPException
from app.db.models import Variant

def ensure_draft(variant: Variant) -> None:
    """Raise 400 STATUS if variant is not draft — single place for Repeated Switches."""
    if variant.status != "draft":
        raise HTTPException(status_code=400, detail={"violatedRule": "STATUS", "message": f"Only draft can be transitioned, current={variant.status}"})

def ensure_draft_for_edit(variant: Variant) -> None:
    """Edit allowed only on draft."""
    if variant.status != "draft":
        raise HTTPException(status_code=400, detail={"violatedRule": "STATUS", "message": f"Only draft variants can be edited, current={variant.status}"})
