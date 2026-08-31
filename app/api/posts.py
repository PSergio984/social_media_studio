"""Posts resource — owns POST /posts and GET /posts."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from typing import Optional
import uuid
from sqlalchemy.orm import Session
from app.db.session import get_db
from app.db.models import Post
from app.services.ingest import ingest_post

router = APIRouter()

class PostCreate(BaseModel):
    sourceUrl: Optional[str] = None
    markdown: Optional[str] = None

def _gen_id() -> str:
    return str(uuid.uuid4())

@router.post("/posts", status_code=201)
async def create_post(body: PostCreate, db: Session = Depends(get_db)):
    if not body.sourceUrl and not body.markdown:
        raise HTTPException(status_code=400, detail={"violatedRule": "INGEST", "message": "Provide sourceUrl or markdown"})
    if body.sourceUrl and body.markdown:
        raise HTTPException(status_code=400, detail={"violatedRule": "INGEST", "message": "Provide sourceUrl or markdown, not both"})
    try:
        result = await ingest_post(sourceUrl=body.sourceUrl, markdown=body.markdown)
    except ValueError as e:
        msg = str(e)
        rule = "INGEST" if "INGEST" in msg else "FETCH_FAILED" if "FETCH_FAILED" in msg else "INGEST"
        raise HTTPException(status_code=400, detail={"violatedRule": rule, "message": msg})
    except Exception as e:
        raise HTTPException(status_code=400, detail={"violatedRule": "FETCH_FAILED", "message": str(e)[:500]})
    post = Post(id=_gen_id(), sourceUrl=result["sourceUrl"], markdown=result["markdown"], sourceOfTruthHash=result["sourceOfTruthHash"])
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
