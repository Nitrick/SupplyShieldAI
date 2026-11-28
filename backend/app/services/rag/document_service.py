import hashlib
import re
import uuid

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

from docx import Document as WordDocument
from pypdf import PdfReader

from app.repositories.rag.document_repository import (
    DocumentRepository,
)


class DocumentService:

    ALLOWED_EXTENSIONS = {
        ".pdf",
        ".docx",
        ".txt",
        ".md",
    }

    MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB

    def __init__(self, storage_root: Path, repository: DocumentRepository):
        self.storage_root = Path(storage_root)
        self.repository = repository

        self.originals_path = self.storage_root / "originals"
        self.extracted_path = self.storage_root / "extracted"

        self.originals_path.mkdir(parents=True, exist_ok=True)
        self.extracted_path.mkdir(parents=True, exist_ok=True)

    def extract_text(self, content: bytes, extension: str):
        if extension == ".pdf":
            reader = PdfReader(BytesIO(content))

            pages = []
            for index, page in enumerate(reader.pages, start=1):
                page_text = page.extract_text() or ""
                pages.append(
                    f"[PAGE {index}]\n{page_text}"
                )

            return "\n\n".join(pages), len(reader.pages)

        if extension == ".docx":
            document = WordDocument(BytesIO(content))

            sections = []

            for paragraph in document.paragraphs:
                if paragraph.text.strip():
                    sections.append(paragraph.text)

            for table_index, table in enumerate(
                document.tables,
                start=1,
            ):
                sections.append(f"[TABLE {table_index}]")

                for row in table.rows:
                    cells = [
                        cell.text.strip()
                        for cell in row.cells
                    ]
                    sections.append(" | ".join(cells))

            return "\n".join(sections), None

        if extension in {".txt", ".md"}:
            try:
                text = content.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = content.decode("utf-16")

            return text, None

        raise ValueError("Unsupported document format.")

    @staticmethod
    def clean_text(text: str):
        text = text.replace("\x00", "")
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    def ingest(self, filename: str, content: bytes, content_type=None):
        if not filename or Path(filename).name != filename:
            raise ValueError("Invalid filename.")

        extension = Path(filename).suffix.lower()

        if extension not in self.ALLOWED_EXTENSIONS:
            raise ValueError(
                f"Unsupported file format: {extension}"
            )

        if not content:
            raise ValueError("The uploaded file is empty.")

        if len(content) > self.MAX_FILE_SIZE:
            raise ValueError(
                "File size exceeds the 20 MB limit."
            )

        checksum = hashlib.sha256(content).hexdigest()

        existing = self.repository.get_by_hash(checksum)

        if existing:
            return {
                "duplicate": True,
                "document": existing,
            }

        extracted_text, page_count = self.extract_text(
            content,
            extension,
        )

        extracted_text = self.clean_text(extracted_text)

        if not extracted_text:
            raise ValueError(
                "No readable text was found in the document."
            )

        document_id = str(uuid.uuid4())

        original_file = (
            self.originals_path /
            f"{document_id}{extension}"
        )

        extracted_file = (
            self.extracted_path /
            f"{document_id}.txt"
        )

        created_at = datetime.now(
            timezone.utc
        ).isoformat()

        try:
            original_file.write_bytes(content)
            extracted_file.write_text(
                extracted_text,
                encoding="utf-8",
            )

            metadata = {
                "document_id": document_id,
                "filename": filename,
                "file_type": extension.lstrip("."),
                "content_type": content_type,
                "file_size": len(content),
                "sha256": checksum,
                "original_path": str(original_file),
                "extracted_path": str(extracted_file),
                "page_count": page_count,
                "extraction_status": "COMPLETED",
                "created_at": created_at,
            }

            self.repository.create(metadata)

        except Exception:
            original_file.unlink(missing_ok=True)
            extracted_file.unlink(missing_ok=True)
            raise

        return {
            "duplicate": False,
            "document": metadata,
        }

    def get_document(self, document_id: str):
        return self.repository.get_by_id(document_id)

    def list_documents(self):
        return self.repository.list_all()