import shutil
from functools import lru_cache
from itertools import batched
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile
from langchain_text_splitters import RecursiveCharacterTextSplitter
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.utils import sanitize_filename
from app.models.document import Document
from app.models.user import User
from app.services.errors import DocumentProcessingError
from app.services.pinecone_store import get_pinecone_service
from app.services.text_extraction import TextExtractionService


class DocumentService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.extractor = TextExtractionService()
        self._vector_store = None
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.settings.upload_chunk_size,
            chunk_overlap=self.settings.upload_chunk_overlap,
        )

    def ingest_upload(self, db: Session, user: User, upload_file: UploadFile) -> tuple[Document, int]:
        raw_name = upload_file.filename or "document"
        filename = sanitize_filename(Path(raw_name).name)
        extension = Path(filename).suffix.lower()
        if extension not in self.extractor.supported_extensions:
            raise DocumentProcessingError("Upload must be a PDF or DOCX file.")

        document = Document(
            id=str(uuid4()),
            user_id=user.id,
            filename=filename,
            stored_path="",
            pinecone_namespace=f"user-{user.id}-doc-{uuid4().hex}",
        )

        stored_path = self.settings.upload_dir / user.id / document.id / filename
        document.stored_path = str(stored_path.relative_to(self.settings.project_root))

        try:
            self._save_upload(upload_file, stored_path)

            extracted_text = self.extractor.extract_text(stored_path)
            chunks = self.splitter.split_text(extracted_text)
            if not chunks:
                raise DocumentProcessingError("The uploaded document could not be split into chunks.")

            self._index_chunks(document=document, user=user, chunks=chunks)

            db.add(document)
            db.commit()
            db.refresh(document)
            return document, len(chunks)
        except Exception as exc:
            db.rollback()
            self._cleanup_file(stored_path)
            try:
                self.vector_store.clear_namespace(document.pinecone_namespace)
            except Exception:
                pass

            if isinstance(exc, DocumentProcessingError):
                raise
            raise DocumentProcessingError(f"Document ingestion failed: {exc}") from exc
        finally:
            upload_file.file.close()

    def list_documents(self, db: Session, user_id: str) -> list[Document]:
        query = (
            select(Document)
            .where(Document.user_id == user_id)
            .order_by(Document.upload_timestamp.desc())
        )
        return list(db.scalars(query).all())

    def get_user_document(self, db: Session, user_id: str, document_id: str) -> Document | None:
        query = select(Document).where(
            Document.id == document_id,
            Document.user_id == user_id,
        )
        return db.scalar(query)

    def _save_upload(self, upload_file: UploadFile, stored_path: Path) -> None:
        stored_path.parent.mkdir(parents=True, exist_ok=True)
        upload_file.file.seek(0)
        with stored_path.open("wb") as output_file:
            shutil.copyfileobj(upload_file.file, output_file)

    def _cleanup_file(self, stored_path: Path) -> None:
        if stored_path.exists():
            stored_path.unlink()

        parent = stored_path.parent
        while parent != self.settings.upload_dir and parent.exists():
            if any(parent.iterdir()):
                break
            parent.rmdir()
            parent = parent.parent

    def _index_chunks(self, document: Document, user: User, chunks: list[str]) -> None:
        for chunk_batch_indices in batched(range(len(chunks)), 96):
            batch_chunks = [chunks[index] for index in chunk_batch_indices]
            embeddings = self.vector_store.embed_texts(batch_chunks, input_type="passage")
            records = []
            for chunk_index, embedding, text in zip(chunk_batch_indices, embeddings, batch_chunks, strict=True):
                records.append(
                    {
                        "id": f"{document.id}-chunk-{chunk_index}",
                        "values": embedding,
                        "metadata": {
                            "document_id": document.id,
                            "user_id": user.id,
                            "filename": document.filename,
                            "chunk_index": chunk_index,
                            "text": text,
                        },
                    }
                )
            self.vector_store.upsert_chunks(document.pinecone_namespace, records)

    @property
    def vector_store(self):
        if self._vector_store is None:
            self._vector_store = get_pinecone_service()
        return self._vector_store


@lru_cache
def get_document_service() -> DocumentService:
    return DocumentService()
