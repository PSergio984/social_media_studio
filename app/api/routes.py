"""
Review workflow + ingestion API — Wired for Probes 1-3,6
POST /posts, POST /posts/{postId}/variants/generate, PATCH /variants/{id}/approve|reject|edit, POST /slots, GETs, history
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from typing import Optional, Literal, List
from datetime import datetime, timezone
import uuid
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.db.session import get_db
from app.db.models import Post, Variant, Slot
from app.services.ingest import ingest_post
from app.core.generator import generate_all
from app.core.constraint_profiles import validate_variant

router = APIRouter()

# --- Schemas ---
class PostCreate(BaseModel):
    sourceUrl: Optional[str] = None
    markdown: Optional[str] = None

class SlotCreate(BaseModel):
    variantId: str
    scheduledAt: datetime

class VariantEdit(BaseModel):
    content: Optional[str] = None
    tone: Optional[str] = None

def _gen_id() -> str:
    return str(uuid.uuid4())

# --- Helpers ---
def _variant_to_dict(v: Variant) -> dict:
    return {
        "id": v.id,
        "postId": v.postId,
        "platform": v.platform,
        "content": v.content,
        "tone": v.tone,
        "status": v.status,
        "createdAt": v.createdAt.isoformat() if v.createdAt else None,
        "updatedAt": v.updatedAt.isoformat() if v.updatedAt else None,
    }

# --- Posts ---
@router.post("/posts", status_code=201)
async def create_post(body: PostCreate, db: Session = Depends(get_db)):
    # Exactly one required — ingest_post handles, but we need to map errors to 400 with violatedRule
    if not body.sourceUrl and not body.markdown:
        raise HTTPException(status_code=400, detail={"violatedRule": "INGEST", "message": "Provide sourceUrl or markdown"})
    if body.sourceUrl and body.markdown:
        # Spec: markdown wins if both, but we treat as allowed — use markdown
        pass
    try:
        result = await ingest_post(sourceUrl=body.sourceUrl, markdown=body.markdown)
    except ValueError as e:
        msg = str(e)
        rule = "INGEST" if "INGEST" in msg else "FETCH_FAILED" if "FETCH_FAILED" in msg else "INGEST"
        raise HTTPException(status_code=400, detail={"violatedRule": rule, "message": msg})
    except Exception as e:
        raise HTTPException(status_code=400, detail={"violatedRule": "FETCH_FAILED", "message": str(e)[:500]})

    post = Post(
        id=_gen_id(),
        sourceUrl=result["sourceUrl"],
        markdown=result["markdown"],
        sourceOfTruthHash=result["sourceOfTruthHash"],
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    return {"id": post.id, "sourceUrl": post.sourceUrl, "markdown": post.markdown, "sourceOfTruthHash": post.sourceOfTruthHash, "createdAt": post.createdAt}

@router.get("/posts")
def list_posts(db: Session = Depends(get_db)):
    posts = db.query(Post).order_by(Post.createdAt.desc()).all()
    return [{"id": p.id, "sourceUrl": p.sourceUrl, "markdown": p.markdown[:200] + ("..." if len(p.markdown) > 200 else ""), "sourceOfTruthHash": p.sourceOfTruthHash, "createdAt": p.createdAt} for p in posts]

@router.get("/posts/{postId}")
def get_post(postId: str, db: Session = Depends(get_db)):
    post = db.get(Post, postId)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return {"id": post.id, "sourceUrl": post.sourceUrl, "markdown": post.markdown, "sourceOfTruthHash": post.sourceOfTruthHash, "createdAt": post.createdAt}

# --- Variants: generate + review ---
@router.post("/posts/{postId}/variants/generate", status_code=201)
def generate_variants(postId: str, db: Session = Depends(get_db)):
    post = db.get(Post, postId)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    # Source of truth invariant: read ONLY posts.markdown
    markdown = post.markdown
    generated = generate_all(markdown)
    created = []
    for platform, data in generated.items():
        content = data["content"]
        tone = data["tone"]
        validation = validate_variant(content=content, tone=tone, platform=platform)
        if not validation["valid"]:
            # Gate: a rule-breaking variant never reaches review — return 400 naming rule
            raise HTTPException(status_code=400, detail={"violatedRule": validation["violatedRule"], "message": validation["message"], "platform": platform})
        v = Variant(
            id=_gen_id(),
            postId=postId,
            platform=platform,
            content=content,
            tone=tone,
            status="draft",
            constraintResult=str(validation),
        )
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
    if v.status != "draft":
        raise HTTPException(status_code=400, detail={"violatedRule": "STATUS", "message": f"Only draft can be approved, current={v.status}"})
    v.status = "approved"
    db.commit()
    db.refresh(v)
    return _variant_to_dict(v)

@router.patch("/variants/{variantId}/reject")
def reject_variant(variantId: str, db: Session = Depends(get_db)):
    v = db.get(Variant, variantId)
    if not v:
        raise HTTPException(status_code=404, detail="Variant not found")
    if v.status != "draft":
        raise HTTPException(status_code=400, detail={"violatedRule": "STATUS", "message": f"Only draft can be rejected, current={v.status}"})
    v.status = "rejected"
    db.commit()
    db.refresh(v)
    return _variant_to_dict(v)

@router.patch("/variants/{variantId}")
def edit_variant(variantId: str, body: VariantEdit, db: Session = Depends(get_db)):
    v = db.get(Variant, variantId)
    if not v:
        raise HTTPException(status_code=404, detail="Variant not found")
    if v.status != "draft":
        raise HTTPException(status_code=400, detail={"violatedRule": "STATUS", "message": f"Only draft variants can be edited, current={v.status}"})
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

# --- Slots: schedule guard ---
@router.post("/slots", status_code=201)
def create_slot(body: SlotCreate, db: Session = Depends(get_db)):
    v = db.get(Variant, body.variantId)
    if not v:
        raise HTTPException(status_code=404, detail="Variant not found")
    if v.status != "approved":
        raise HTTPException(status_code=400, detail={"violatedRule": "STATUS", "message": "Only approved variants can be scheduled"})
    # Ensure scheduledAt is timezone-aware; store as UTC
    scheduled_at = body.scheduledAt
    if scheduled_at.tzinfo is None:
        scheduled_at = scheduled_at.replace(tzinfo=timezone.utc)
    slot = Slot(
        id=_gen_id(),
        variantId=body.variantId,
        scheduledAt=scheduled_at,
        status="pending",
    )
    db.add(slot)
    db.commit()
    db.refresh(slot)
    return {"id": slot.id, "variantId": slot.variantId, "scheduledAt": slot.scheduledAt, "status": slot.status}

@router.get("/slots")
def list_slots(variantId: Optional[str] = None, status: Optional[str] = None, db: Session = Depends(get_db)):
    q = db.query(Slot)
    if variantId:
        q = q.filter(Slot.variantId == variantId)
    if status:
        q = q.filter(Slot.status == status)
    slots = q.order_by(Slot.scheduledAt.asc()).all()
    return [{"id": s.id, "variantId": s.variantId, "scheduledAt": s.scheduledAt, "status": s.status} for s in slots]

@router.get("/publish/history")
def publish_history(variantId: Optional[str] = None, slotId: Optional[str] = None, platform: Optional[str] = None, limit: int = Query(100, ge=1, le=1000), db: Session = Depends(get_db)):
    from app.scheduler.history import get_history
    # get_history expects session; we have db
    rows = get_history(db, variant_id=variantId, slot_id=slotId, platform=platform, limit=limit)
    return rows
