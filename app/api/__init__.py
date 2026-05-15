from fastapi import APIRouter

from app.api import auth, chat, documents, pages, voice


api_router = APIRouter()
api_router.include_router(pages.router)
api_router.include_router(auth.router)
api_router.include_router(documents.router)
api_router.include_router(chat.router)
api_router.include_router(voice.router)
