from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.chat import ChatSource


DynamicVariable = str | int | float | bool


class VoiceSessionRequest(BaseModel):
    document_id: str | None = None


class VoiceSessionResponse(BaseModel):
    signed_url: str
    expires_at: datetime
    dynamic_variables: dict[str, DynamicVariable]


class VoiceQueryRequest(BaseModel):
    query: str = Field(min_length=3, max_length=5000)
    language: str | None = Field(default=None, max_length=64)


class VoiceScope(BaseModel):
    label: str
    document_id: str | None = None
    document_ids: list[str]
    document_names: list[str]


class VoiceQueryResponse(BaseModel):
    answer: str
    sources: list[ChatSource]
    scope: VoiceScope
