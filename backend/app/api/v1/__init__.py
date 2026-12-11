from fastapi import APIRouter

from app.api.v1 import auth, read, workspace

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(workspace.router)
api_router.include_router(read.router)
