from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    query: str = Field(min_length=3, max_length=5000)
    document_id: str | None = None
    language: str | None = Field(default=None, max_length=64)
    top_k: int | None = Field(default=None, ge=1, le=10)


class ChatSource(BaseModel):
    document_id: str
    filename: str
    score: float
    excerpt: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[ChatSource]

