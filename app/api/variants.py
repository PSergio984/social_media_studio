# mypy: ignore-errors
"""Variants resource — owns generate, list, get, approve, reject, edit."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
import uuid
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import Variant
from app.core.generator import generate_all
from app.core.constraint_profiles import validate_variant
from app.api.helpers import ensure_draft, ensure_draft_for_edit

router = APIRouter()

class VariantEdit(BaseModel):
    content: Optional[str] = None
    tone: Optional[str] = None

def _gen_id() -> str:
    return str(uuid.uuid4())

def _variant_to_dict(v: Variant) -> dict:
    return {"id": v.id, "postId": v.postId, "platform": v.platform, "content": v.content, "tone": v.tone, "status": v.status, "createdAt": v.createdAt.isoformat() if v.createdAt else None, "updatedAt": v.updatedAt.isoformat() if v.updatedAt else None}

@router.post("/posts/{postId}/variants/generate", status_code=201)
def generate_variants(postId: str, db: Session = Depends(get_db)):
    from app.db.models import Post
    post = db.get(Post, postId)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    markdown = post.markdown
    generated = generate_all(markdown)
    created = []
    for platform, data in generated.items():
        content = data["content"]
        tone = data["tone"]
        validation = validate_variant(content=content, tone=tone, platform=platform)
        if not validation["valid"]:
            raise HTTPException(status_code=400, detail={"violatedRule": validation["violatedRule"], "message": validation["message"], "platform": platform})
        v = Variant(id=_gen_id(), postId=postId, platform=platform, content=content, tone=tone, status="draft", constraintResult=str(validation))
        db.add(v)
        created.append(v)
    db.commit()
    for v in created:
        db.refresh(v)
    return [_variant_to_dict(v) for v in created]

@router.get("/variants")
def list_variants(postId: Optional[str] = None, platform: Optional[str] = None, status: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Variant)
    if postId:
        q = q.filter(Variant.postId == postId)
    if platform:
        q = q.filter(Variant.platform == platform)
    if status:
        q = q.filter(Variant.status == status)
    variants = q.order_by(Variant.createdAt.desc()).all()
    return [_variant_to_dict(v) for v in variants]

@router.get("/variants/{variantId}")
def get_variant(variantId: str, db: Session = Depends(get_db)):
    v = db.get(Variant, variantId)
    if not v:
        raise HTTPException(status_code=404, detail="Variant not found")
    return _variant_to_dict(v)

@router.patch("/variants/{variantId}/approve")
def approve_variant(variantId: str, db: Session = Depends(get_db)):
    v = db.get(Variant, variantId)
    if not v:
        raise HTTPException(status_code=404, detail="Variant not found")
    ensure_draft(v)
    v.status = "approved"
    db.commit()
    db.refresh(v)
    return _variant_to_dict(v)

@router.patch("/variants/{variantId}/reject")
def reject_variant(variantId: str, db: Session = Depends(get_db)):
    v = db.get(Variant, variantId)
    if not v:
        raise HTTPException(status_code=404, detail="Variant not found")
    ensure_draft(v)
    v.status = "rejected"
    db.commit()
    db.refresh(v)
    return _variant_to_dict(v)

@router.patch("/variants/{variantId}")
def edit_variant(variantId: str, body: VariantEdit, db: Session = Depends(get_db)):
    v = db.get(Variant, variantId)
    if not v:
        raise HTTPException(status_code=404, detail="Variant not found")
    ensure_draft_for_edit(v)
    new_content = body.content if body.content is not None else v.content
    new_tone = body.tone if body.tone is not None else v.tone
    validation = validate_variant(content=new_content, tone=new_tone, platform=v.platform)
    if not validation["valid"]:
        raise HTTPException(status_code=400, detail={"violatedRule": validation["violatedRule"], "message": validation["message"]})
    v.content = new_content
    v.tone = new_tone
    v.constraintResult = str(validation)
    db.commit()
    db.refresh(v)
    return _variant_to_dict(v)
