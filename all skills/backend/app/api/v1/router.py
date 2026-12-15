from fastapi import APIRouter

from app.api.v1.repositories import router as repository_router

router = APIRouter()
router.include_router(repository_router)
