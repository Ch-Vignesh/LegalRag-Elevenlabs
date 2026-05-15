from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db, get_voice_session_principal
from app.models.user import User
from app.schemas.voice import (
    VoiceQueryRequest,
    VoiceQueryResponse,
    VoiceSessionRequest,
    VoiceSessionResponse,
)
from app.services.errors import ConfigurationError, DocumentProcessingError, VoiceSessionError
from app.services.voice import get_voice_service


router = APIRouter(prefix="/api/voice", tags=["voice"])


@router.post("/session", response_model=VoiceSessionResponse)
def create_voice_session(
    payload: VoiceSessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> VoiceSessionResponse:
    voice_service = get_voice_service()
    try:
        return voice_service.create_widget_session(
            db,
            current_user,
            document_id=payload.document_id,
        )
    except DocumentProcessingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except VoiceSessionError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/query", response_model=VoiceQueryResponse)
def query_voice_context(
    payload: VoiceQueryRequest,
    db: Session = Depends(get_db),
    principal=Depends(get_voice_session_principal),
) -> VoiceQueryResponse:
    voice_service = get_voice_service()
    try:
        return voice_service.answer_voice_query(
            db,
            principal.user,
            query=payload.query,
            document_id=principal.document_id,
            language=payload.language,
        )
    except DocumentProcessingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
