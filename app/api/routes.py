"""
Review workflow API — Decision from #8
Routes: POST /posts, POST /posts/{postId}/variants/generate, PATCH /variants/{id}/approve|reject|edit,
        POST /slots, GET /variants, GET /publish/history
See ADR 0005. Generation reads ONLY posts.markdown; validation gate before review.
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, Literal
from datetime import datetime

router = APIRouter()

# --- Schemas ---
class PostCreate(BaseModel):
    sourceUrl: Optional[str] = None
    markdown: Optional[str] = None

class VariantGenerateRequest(BaseModel):
    pass  # postId in path

class VariantEdit(BaseModel):
    content: Optional[str] = None
    tone: Optional[str] = None

class SlotCreate(BaseModel):
    variantId: str
    scheduledAt: datetime

# --- Posts ---
@router.post("/posts", status_code=201)
async def create_post(body: PostCreate):
    """
    Ingest URL or markdown → stored Post (delegates to ingest service, ticket #9).
    Enforces: exactly one of sourceUrl|markdown required.
    """
    raise NotImplementedError  # wired in Phase 2

# --- Variants: generate + review ---
@router.post("/posts/{postId}/variants/generate", status_code=201)
async def generate_variants(postId: str):
    """
    Reads ONLY posts.markdown for postId, calls templates per platform,
    runs validate_variant() per Constraint Profile (ticket #2).
    If any profile fails → 400 {violatedRule, message} and no Variant created.
    Else creates Variants per platform with status=draft.
    Probe 2 proof: bad variant blocked with named rule before review.
    """
    raise NotImplementedError

@router.patch("/variants/{variantId}/approve")
async def approve_variant(variantId: str):
    """draft -> approved; else 400 STATUS"""
    raise NotImplementedError

@router.patch("/variants/{variantId}/reject")
async def reject_variant(variantId: str):
    """draft -> rejected; terminal"""
    raise NotImplementedError

@router.patch("/variants/{variantId}")
async def edit_variant(variantId: str, body: VariantEdit):
    """
    Edit content/tone — allowed only when status==draft, re-runs validate_variant.
    If valid → update content/tone; if violates → 400 {violatedRule} and no update.
    """
    raise NotImplementedError

@router.get("/variants")
async def list_variants(postId: Optional[str] = None, platform: Optional[str] = None, status: Optional[str] = None):
    raise NotImplementedError

# --- Slots: schedule guard ---
@router.post("/slots", status_code=201)
async def create_slot(body: SlotCreate):
    """
    Only approved Variants may be scheduled.
    If variant.status != approved → 400 {violatedRule: STATUS, message: 'Only approved variants can be scheduled'} (Probe 3)
    Else creates Slot(status=pending) for scheduler.
    """
    raise NotImplementedError

@router.get("/publish/history")
async def publish_history(variantId: Optional[str] = None, slotId: Optional[str] = None, platform: Optional[str] = None):
    """Delegates to app.scheduler.history.get_history (ticket #5)"""
    raise NotImplementedError
