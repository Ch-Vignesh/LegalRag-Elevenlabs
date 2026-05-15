from dataclasses import dataclass
from functools import lru_cache
from itertools import batched
from typing import Any, Sequence

from pinecone import Pinecone

from app.core.config import get_settings
from app.services.errors import ConfigurationError


@dataclass(slots=True)
class SearchHit:
    id: str
    score: float
    metadata: dict[str, Any]


class PineconeService:
    def __init__(self) -> None:
        self.settings = get_settings()
        if not self.settings.pinecone_api_key:
            raise ConfigurationError("PINECONE_API_KEY is not configured.")

        self.client = Pinecone(api_key=self.settings.pinecone_api_key)
        self.index = self.client.Index(self.settings.pinecone_index_name)

    def embed_texts(self, texts: Sequence[str], *, input_type: str) -> list[list[float]]:
        if not texts:
            return []

        response = self.client.inference.embed(
            model=self.settings.pinecone_embedding_model,
            inputs=list(texts),
            parameters={
                "input_type": input_type,
                "truncate": "END",
                "dimension": self.settings.pinecone_embedding_dimension,
            },
        )
        data = getattr(response, "data", response)
        return [self._embedding_values(item) for item in data]

    def upsert_chunks(self, namespace: str, vectors: Sequence[dict[str, Any]]) -> None:
        for batch in batched(vectors, 96):
            self.index.upsert(vectors=list(batch), namespace=namespace)

    def query_namespace(
        self,
        namespace: str,
        query_vector: Sequence[float],
        *,
        top_k: int,
    ) -> list[SearchHit]:
        response = self.index.query(
            namespace=namespace,
            vector=list(query_vector),
            top_k=top_k,
            include_metadata=True,
            include_values=False,
        )
        matches = getattr(response, "matches", [])
        return [
            SearchHit(
                id=self._match_value(match, "id", ""),
                score=float(self._match_value(match, "score", 0.0)),
                metadata=dict(self._match_value(match, "metadata", {}) or {}),
            )
            for match in matches
        ]

    def clear_namespace(self, namespace: str) -> None:
        self.index.delete(delete_all=True, namespace=namespace)

    def _embedding_values(self, item: Any) -> list[float]:
        if hasattr(item, "values"):
            return list(item.values)
        if isinstance(item, dict):
            values = item.get("values") or item.get("embedding")
            if values is not None:
                return list(values)
        raise ValueError("Unexpected Pinecone embedding payload.")

    def _match_value(self, match: Any, key: str, default: Any) -> Any:
        if hasattr(match, key):
            return getattr(match, key)
        if isinstance(match, dict):
            return match.get(key, default)
        return default


@lru_cache
def get_pinecone_service() -> PineconeService:
    return PineconeService()

