"""
Aggregated router — fixes Divergent Change: each resource owns its file.
This file only wires sub-routers (posts, variants, slots, history) and re-exports helpers.
"""
from fastapi import APIRouter
from .posts import router as posts_router
from .variants import router as variants_router
from .slots import router as slots_router
from .history import router as history_router

router = APIRouter()
router.include_router(posts_router)
router.include_router(variants_router)
router.include_router(slots_router)
router.include_router(history_router)

# Re-export for backwards compat where tests import helpers directly
from .helpers import ensure_draft, ensure_draft_for_edit  # noqa: F401
