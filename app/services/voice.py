from datetime import datetime, timedelta, timezone
from functools import lru_cache

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import create_voice_session_token
from app.models.document import Document
from app.models.user import User
from app.schemas.voice import VoiceQueryResponse, VoiceScope, VoiceSessionResponse
from app.services.errors import ConfigurationError, VoiceSessionError
from app.services.rag import RagService, get_rag_service


class VoiceService:
    signed_url_endpoint = "https://api.elevenlabs.io/v1/convai/conversation/get-signed-url"

    def __init__(self, rag_service: RagService | None = None) -> None:
        self.settings = get_settings()
        self.rag_service = rag_service or get_rag_service()

    def create_widget_session(
        self,
        db: Session,
        user: User,
        *,
        document_id: str | None = None,
    ) -> VoiceSessionResponse:
        self._validate_configuration()
        documents = self.rag_service.resolve_documents(db, user.id, document_id)

        expires_at = datetime.now(timezone.utc) + timedelta(
            minutes=self.settings.voice_session_ttl_minutes
        )
        voice_token = create_voice_session_token(
            user.id,
            document_id=document_id,
            expires_delta=timedelta(minutes=self.settings.voice_session_ttl_minutes),
        )
        signed_url = self._get_signed_url()
        scope = self._build_scope(documents, document_id)

        dynamic_variables: dict[str, str | int | float | bool] = {
            "user_name": user.username,
            "document_scope_label": scope.label,
            "document_names": ", ".join(scope.document_names),
            "document_count": len(scope.document_ids),
            "secret__voice_session_token": voice_token,
        }
        if document_id:
            dynamic_variables["selected_document_name"] = scope.document_names[0]

        return VoiceSessionResponse(
            signed_url=signed_url,
            expires_at=expires_at,
            dynamic_variables=dynamic_variables,
        )

    def answer_voice_query(
        self,
        db: Session,
        user: User,
        *,
        query: str,
        document_id: str | None = None,
        language: str | None = None,
    ) -> VoiceQueryResponse:
        answer = self.rag_service.answer_question(
            db,
            user,
            query=query,
            document_id=document_id,
            language=language,
        )
        documents = self.rag_service.resolve_documents(db, user.id, document_id)
        scope = self._build_scope(documents, document_id)
        return VoiceQueryResponse(answer=answer.answer, sources=answer.sources, scope=scope)

    def _get_signed_url(self) -> str:
        try:
            response = httpx.get(
                self.signed_url_endpoint,
                headers={"xi-api-key": self.settings.elevenlabs_api_key or ""},
                params={"agent_id": self.settings.elevenlabs_agent_id},
                timeout=15.0,
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise VoiceSessionError(f"Could not create ElevenLabs widget session: {exc}") from exc

        signed_url = str(response.json().get("signed_url", "")).strip()
        if not signed_url:
            raise VoiceSessionError("ElevenLabs did not return a signed widget URL.")
        return signed_url

    def _build_scope(self, documents: list[Document], document_id: str | None) -> VoiceScope:
        if document_id and documents:
            label = f"Selected document: {documents[0].filename}"
        else:
            label = f"All uploaded documents ({len(documents)})"

        return VoiceScope(
            label=label,
            document_id=document_id,
            document_ids=[document.id for document in documents],
            document_names=[document.filename for document in documents],
        )

    def _validate_configuration(self) -> None:
        if not self.settings.elevenlabs_api_key:
            raise ConfigurationError("ELEVENLABS_API_KEY is not configured.")
        if not self.settings.elevenlabs_agent_id:
            raise ConfigurationError("ELEVENLABS_AGENT_ID is not configured.")


@lru_cache
def get_voice_service() -> VoiceService:
    return VoiceService()
