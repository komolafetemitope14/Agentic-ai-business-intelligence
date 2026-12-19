import hashlib
import re
from pathlib import Path
from typing import cast

import pymupdf

from backend.app.schemas.document import (
    DocumentPage,
    DocumentType,
    KnowledgeDocument,
)


class DocumentLoadError(Exception):
    """Raised when a knowledge document cannot be loaded."""


class DocumentLoader:
    SUPPORTED_EXTENSIONS = {
        ".pdf",
        ".md",
        ".txt",
    }

    MAX_FILE_SIZE = 10 * 1024 * 1024
    MAX_PDF_PAGES = 100
    MAX_EXTRACTED_CHARACTERS = 1_000_000

    @staticmethod
    def normalize_text(text: str) -> str:
        text = text.replace("\r\n", "\n")
        text = text.replace("\r", "\n")

        text = "".join(
            character
            for character in text
            if character in "\n\t"
            or character.isprintable()
        )

        text = re.sub(r"[ \t]+", " ", text)

        text = "\n".join(
            line.strip()
            for line in text.splitlines()
        )

        text = re.sub(r"\n{3,}", "\n\n", text)

        return text.strip()

    def load(
        self,
        file_path: str | Path,
    ) -> KnowledgeDocument:
        path = Path(file_path)

        extension = path.suffix.lower()

        if extension not in self.SUPPORTED_EXTENSIONS:
            raise DocumentLoadError(
                "Unsupported document format."
            )

        if not path.is_file():
            raise DocumentLoadError(
                "Document file does not exist."
            )

        if len(path.name) > 255:
            raise DocumentLoadError(
                "Document filename is too long."
            )

        try:
            with path.open("rb") as file:
                content = file.read(
                    self.MAX_FILE_SIZE + 1
                )
        except OSError as error:
            raise DocumentLoadError(
                "Unable to read document."
            ) from error

        if not content:
            raise DocumentLoadError(
                "Document is empty."
            )

        if len(content) > self.MAX_FILE_SIZE:
            raise DocumentLoadError(
                "Document exceeds the maximum file size."
            )

        document_id = hashlib.sha256(
            content
        ).hexdigest()

        if extension == ".pdf":
            pages, page_count = self._load_pdf(
                content
            )
        else:
            pages = self._load_text(content)
            page_count = 1

        if not pages:
            raise DocumentLoadError(
                "Document contains no extractable text."
            )

        return KnowledgeDocument(
            document_id=document_id,
            filename=path.name,
            document_type=cast(
                DocumentType,
                extension[1:],
            ),
            file_size_bytes=len(content),
            page_count=page_count,
            pages=tuple(pages),
        )

    def _load_text(
        self,
        content: bytes,
    ) -> list[DocumentPage]:
        try:
            raw_text = content.decode("utf-8-sig")
        except UnicodeDecodeError as error:
            raise DocumentLoadError(
                "Document must use UTF-8 encoding."
            ) from error

        if "\x00" in raw_text:
            raise DocumentLoadError(
                "Document contains invalid text data."
            )

        text = self.normalize_text(raw_text)

        if not text:
            raise DocumentLoadError(
                "Document contains no extractable text."
            )

        if len(text) > self.MAX_EXTRACTED_CHARACTERS:
            raise DocumentLoadError(
                "Extracted text exceeds the allowed limit."
            )

        return [
            DocumentPage(
                page_number=1,
                text=text,
            )
        ]

    def _load_pdf(
        self,
        content: bytes,
    ) -> tuple[list[DocumentPage], int]:
        pages: list[DocumentPage] = []
        character_count = 0

        try:
            with pymupdf.open(
                stream=content,
                filetype="pdf",
            ) as document:

                if not document.is_pdf:
                    raise DocumentLoadError(
                        "Invalid PDF document."
                    )

                if document.needs_pass:
                    raise DocumentLoadError(
                        "Encrypted PDFs are not supported."
                    )

                page_count = len(document)

                if page_count > self.MAX_PDF_PAGES:
                    raise DocumentLoadError(
                        "PDF exceeds the maximum page count."
                    )

                for index, page in enumerate(document):
                    text = self.normalize_text(
                        page.get_text("text", sort=True)
                    )

                    if not text:
                        continue

                    character_count += len(text)

                    if (
                        character_count
                        > self.MAX_EXTRACTED_CHARACTERS
                    ):
                        raise DocumentLoadError(
                            "Extracted text exceeds "
                            "the allowed limit."
                        )

                    pages.append(
                        DocumentPage(
                            page_number=index + 1,
                            text=text,
                        )
                    )

        except DocumentLoadError:
            raise

        except (
            RuntimeError,
            ValueError,
            OSError,
        ) as error:
            raise DocumentLoadError(
                "Unable to extract text from PDF."
            ) from error

        return pages, page_count
