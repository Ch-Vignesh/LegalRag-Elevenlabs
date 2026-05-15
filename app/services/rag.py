from functools import lru_cache

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI
from sqlalchemy.orm import Session

from app.models.document import Document
from app.core.config import get_settings
from app.models.user import User
from app.schemas.chat import ChatResponse, ChatSource
from app.services.documents import get_document_service
from app.services.errors import ConfigurationError, DocumentProcessingError
from app.services.pinecone_store import get_pinecone_service


PROMPT_TEMPLATE = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            "You are a legal assistant. Use only the supplied context. "
            "If the context is insufficient, say that you do not have enough information. "
            "Explain in simple language and avoid legal jargon.",
        ),
        (
            "human",
            "Context:\n{context}\n\n"
            "User question:\n{query}\n\n"
            "Language instruction:\n{language_instruction}\n\n"
            "Return a concise, practical answer grounded only in the context.",
        ),
    ]
)


class RagService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._vector_store = None
        self.document_service = get_document_service()

    def answer_question(
        self,
        db: Session,
        user: User,
        *,
        query: str,
        document_id: str | None = None,
        language: str | None = None,
        top_k: int | None = None,
    ) -> ChatResponse:
        documents = self.resolve_documents(db, user.id, document_id)
        query_vector = self.vector_store.embed_texts([query], input_type="query")[0]
        max_hits = top_k or self.settings.top_k_default

        hits = []
        for document in documents:
            hits.extend(
                self.vector_store.query_namespace(
                    document.pinecone_namespace,
                    query_vector,
                    top_k=max_hits,
                )
            )

        hits.sort(key=lambda hit: hit.score, reverse=True)
        hits = hits[:max_hits]
        if not hits:
            raise DocumentProcessingError("No relevant context was found in your uploaded documents.")

        context_blocks = []
        sources = []
        for index, hit in enumerate(hits, start=1):
            metadata = hit.metadata
            text = str(metadata.get("text", "")).strip()
            filename = str(metadata.get("filename", "Unknown document"))
            document_ref = str(metadata.get("document_id", ""))
            context_blocks.append(f"Source {index} | {filename}\n{text}")
            sources.append(
                ChatSource(
                    document_id=document_ref,
                    filename=filename,
                    score=round(hit.score, 4),
                    excerpt=self._excerpt(text),
                )
            )

        answer = self._chain().invoke(
            {
                "context": "\n\n".join(context_blocks),
                "query": query.strip(),
                "language_instruction": language
                or "Respond in the same language as the user's question unless they explicitly ask for another language.",
            }
        )

        return ChatResponse(answer=answer.strip(), sources=sources)

    def resolve_documents(
        self,
        db: Session,
        user_id: str,
        document_id: str | None = None,
    ) -> list[Document]:
        if document_id:
            document = self.document_service.get_user_document(db, user_id, document_id)
            if not document:
                raise DocumentProcessingError("The selected document was not found.")
            return [document]

        documents = self.document_service.list_documents(db, user_id)
        if not documents:
            raise DocumentProcessingError("Upload at least one document before querying the assistant.")
        return documents

    def _chain(self):
        if not self.settings.google_api_key:
            raise ConfigurationError("GOOGLE_API_KEY is not configured.")

        llm = ChatGoogleGenerativeAI(
            model=self.settings.gemini_model,
            google_api_key=self.settings.google_api_key,
            temperature=0.2,
        )
        return PROMPT_TEMPLATE | llm | StrOutputParser()

    def _excerpt(self, text: str, limit: int = 220) -> str:
        if len(text) <= limit:
            return text
        return f"{text[:limit].rstrip()}..."

    @property
    def vector_store(self):
        if self._vector_store is None:
            self._vector_store = get_pinecone_service()
        return self._vector_store


@lru_cache
def get_rag_service() -> RagService:
    return RagService()
