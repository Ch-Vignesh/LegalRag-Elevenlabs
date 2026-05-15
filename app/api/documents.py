from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.document import DocumentResponse, DocumentUploadResponse
from app.services.documents import get_document_service
from app.services.errors import ConfigurationError, DocumentProcessingError


router = APIRouter(prefix="/api", tags=["documents"])


@router.post("/upload_document", response_model=DocumentUploadResponse, status_code=status.HTTP_201_CREATED)
def upload_document(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DocumentUploadResponse:
    document_service = get_document_service()
    try:
        document, chunk_count = document_service.ingest_upload(db, current_user, file)
    except DocumentProcessingError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    return DocumentUploadResponse(
        document=DocumentResponse.model_validate(document),
        chunk_count=chunk_count,
    )


@router.get("/documents", response_model=list[DocumentResponse])
def list_documents(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[DocumentResponse]:
    document_service = get_document_service()
    documents = document_service.list_documents(db, current_user.id)
    return [DocumentResponse.model_validate(document) for document in documents]
