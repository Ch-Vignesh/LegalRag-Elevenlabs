import re
from pathlib import Path

from docx import Document as WordDocument
from pypdf import PdfReader

from app.services.errors import DocumentProcessingError


class TextExtractionService:
    supported_extensions = {".pdf", ".docx"}

    def extract_text(self, file_path: Path) -> str:
        suffix = file_path.suffix.lower()

        if suffix == ".pdf":
            text = self._extract_from_pdf(file_path)
        elif suffix == ".docx":
            text = self._extract_from_docx(file_path)
        else:
            raise DocumentProcessingError("Only PDF and DOCX files are supported.")

        normalized = self._normalize_text(text)
        if not normalized:
            raise DocumentProcessingError("No extractable text was found in the uploaded document.")
        return normalized

    def _extract_from_pdf(self, file_path: Path) -> str:
        reader = PdfReader(str(file_path))
        return "\n".join(page.extract_text() or "" for page in reader.pages)

    def _extract_from_docx(self, file_path: Path) -> str:
        document = WordDocument(str(file_path))
        return "\n".join(paragraph.text for paragraph in document.paragraphs)

    def _normalize_text(self, text: str) -> str:
        cleaned = re.sub(r"\r\n?", "\n", text)
        cleaned = re.sub(r"[ \t]+", " ", cleaned)
        cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
        return cleaned.strip()

