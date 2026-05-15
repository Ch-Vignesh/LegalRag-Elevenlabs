from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "Legal Document Assistant"
    debug: bool = Field(default=False, alias="APP_DEBUG")
    database_url: str = "sqlite:///./legal_rag.db"
    secret_key: str = Field(default="change-me-in-production", alias="SECRET_KEY")
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24

    pinecone_api_key: str | None = Field(default=None, alias="PINECONE_API_KEY")
    pinecone_index_name: str = Field(default="legal-docs", alias="PINECONE_INDEX_NAME")
    pinecone_embedding_model: str = Field(
        default="llama-text-embed-v2",
        alias="PINECONE_EMBEDDING_MODEL",
    )
    pinecone_embedding_dimension: int = Field(
        default=768,
        alias="PINECONE_EMBEDDING_DIMENSION",
    )

    google_api_key: str | None = Field(default=None, alias="GOOGLE_API_KEY")
    gemini_model: str = Field(default="gemini-2.5-flash", alias="GEMINI_MODEL")

    elevenlabs_api_key: str | None = Field(default=None, alias="ELEVENLABS_API_KEY")
    elevenlabs_agent_id: str | None = Field(default=None, alias="ELEVENLABS_AGENT_ID")

    public_base_url: str = Field(default="http://localhost:8000", alias="PUBLIC_BASE_URL")

    top_k_default: int = 5
    upload_chunk_size: int = 500
    upload_chunk_overlap: int = 50
    voice_session_ttl_minutes: int = Field(default=15, alias="VOICE_SESSION_TTL_MINUTES")

    @property
    def project_root(self) -> Path:
        return ROOT_DIR

    @property
    def templates_dir(self) -> Path:
        return self.project_root / "app" / "templates"

    @property
    def static_dir(self) -> Path:
        return self.project_root / "app" / "static"

    @property
    def storage_dir(self) -> Path:
        return self.project_root / "storage"

    @property
    def upload_dir(self) -> Path:
        return self.storage_dir / "uploads"

    def ensure_directories(self) -> None:
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.upload_dir.mkdir(parents=True, exist_ok=True)


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
