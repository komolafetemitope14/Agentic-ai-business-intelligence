import hashlib
import json
from typing import Any

from transformers import AutoTokenizer

from backend.app.schemas.document import (
    DocumentChunk,
    KnowledgeDocument,
)


class DocumentChunkingError(Exception):
    """Raised when document chunking fails."""


class DocumentChunker:
    DEFAULT_MODEL = (
        "sentence-transformers/all-MiniLM-L6-v2"
    )

    DEFAULT_CHUNK_SIZE = 200
    DEFAULT_CHUNK_OVERLAP = 40
    MODEL_SEQUENCE_LIMIT = 256
    MAX_CHUNKS = 10_000

    def __init__(
        self,
        model_name: str = DEFAULT_MODEL,
        chunk_size: int = DEFAULT_CHUNK_SIZE,
        chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
        tokenizer: Any | None = None,
        local_files_only: bool = True,
    ) -> None:
        if not 1 <= chunk_size <= 254:
            raise ValueError(
                "Chunk size must be between 1 and 254."
            )

        if not 0 <= chunk_overlap < chunk_size:
            raise ValueError(
                "Chunk overlap must be smaller "
                "than chunk size."
            )

        self.model_name = model_name
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

        try:
            self.tokenizer = (
                tokenizer
                if tokenizer is not None
                else AutoTokenizer.from_pretrained(
                    model_name,
                    use_fast=True,
                    trust_remote_code=False,
                    local_files_only=local_files_only,
                )
            )
        except Exception as error:
            raise DocumentChunkingError(
                "Unable to initialize the tokenizer."
            ) from error

        if not self.tokenizer.is_fast:
            raise DocumentChunkingError(
                "A fast tokenizer is required."
            )

        special_tokens = (
            self.tokenizer.num_special_tokens_to_add(
                pair=False
            )
        )

        if (
            chunk_size + special_tokens
            > self.MODEL_SEQUENCE_LIMIT
        ):
            raise ValueError(
                "Chunk size exceeds the model limit."
            )

    def _count_tokens(
        self,
        text: str,
    ) -> int:
        return len(
            self.tokenizer.encode(
                text,
                add_special_tokens=False,
                truncation=False,
                verbose=False,
            )
        )

    def _create_chunk_id(
        self,
        document_id: str,
        page_number: int,
        token_start: int,
        token_end: int,
        text: str,
    ) -> str:
        payload = json.dumps(
            {
                "document_id": document_id,
                "page_number": page_number,
                "token_start": token_start,
                "token_end": token_end,
                "model_name": self.model_name,
                "chunk_size": self.chunk_size,
                "chunk_overlap": self.chunk_overlap,
                "text": text,
            },
            sort_keys=True,
            ensure_ascii=False,
        )

        return hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()

    def chunk_document(
        self,
        document: KnowledgeDocument,
    ) -> tuple[DocumentChunk, ...]:
        chunks: list[DocumentChunk] = []

        try:
            for page in document.pages:
                encoding = self.tokenizer(
                    page.text,
                    add_special_tokens=False,
                    return_offsets_mapping=True,
                    truncation=False,
                    verbose=False,
                )

                offsets = encoding["offset_mapping"]

                total_tokens = len(offsets)

                if total_tokens == 0:
                    continue

                start = 0

                while start < total_tokens:
                    end = min(
                        start + self.chunk_size,
                        total_tokens,
                    )

                    while end > start:
                        char_start = offsets[start][0]
                        char_end = offsets[end - 1][1]

                        chunk_text = page.text[
                            char_start:char_end
                        ].strip()

                        token_count = self._count_tokens(
                            chunk_text
                        )

                        if (
                            chunk_text
                            and 0 < token_count
                            <= self.chunk_size
                        ):
                            break

                        end -= 1

                    if end <= start:
                        raise DocumentChunkingError(
                            "Unable to create a valid "
                            "token window."
                        )

                    if len(chunks) >= self.MAX_CHUNKS:
                        raise DocumentChunkingError(
                            "Document exceeds the "
                            "maximum chunk count."
                        )

                    chunks.append(
                        DocumentChunk(
                            chunk_id=self._create_chunk_id(
                                document.document_id,
                                page.page_number,
                                start,
                                end,
                                chunk_text,
                            ),
                            document_id=(
                                document.document_id
                            ),
                            filename=document.filename,
                            document_type=(
                                document.document_type
                            ),
                            page_number=page.page_number,
                            chunk_index=len(chunks),
                            text=chunk_text,
                            token_count=token_count,
                            token_start=start,
                            token_end=end,
                        )
                    )

                    if end == total_tokens:
                        break

                    start = max(
                        start + 1,
                        end - self.chunk_overlap,
                    )

        except DocumentChunkingError:
            raise

        except Exception as error:
            raise DocumentChunkingError(
                "Unable to chunk document."
            ) from error

        if not chunks:
            raise DocumentChunkingError(
                "Document produced no valid chunks."
            )

        return tuple(chunks)
