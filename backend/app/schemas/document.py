from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


DocumentType = Literal["pdf", "md", "txt"]


class DocumentPage(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
    )

    page_number: int = Field(ge=1)
    text: str = Field(min_length=1)


class KnowledgeDocument(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
    )

    document_id: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    filename: str = Field(
        min_length=1,
        max_length=255,
    )

    document_type: DocumentType

    file_size_bytes: int = Field(gt=0)

    page_count: int = Field(ge=1)

    pages: tuple[DocumentPage, ...] = Field(
        min_length=1
    )

    @model_validator(mode="after")
    def validate_pages(self) -> "KnowledgeDocument":
        page_numbers = [
            page.page_number
            for page in self.pages
        ]

        if len(page_numbers) != len(set(page_numbers)):
            raise ValueError(
                "Duplicate page numbers are not allowed."
            )

        if page_numbers != sorted(page_numbers):
            raise ValueError(
                "Pages must be ordered."
            )

        if any(
            number > self.page_count
            for number in page_numbers
        ):
            raise ValueError(
                "Page number exceeds document page count."
            )

        if any(
            not page.text.strip()
            for page in self.pages
        ):
            raise ValueError(
                "Document pages must contain text."
            )

        return self

    @property
    def character_count(self) -> int:
        return sum(
            len(page.text)
            for page in self.pages
        )


class DocumentChunk(BaseModel):
    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
    )

    chunk_id: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    document_id: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    filename: str = Field(
        min_length=1,
        max_length=255,
    )

    document_type: DocumentType

    page_number: int = Field(ge=1)

    chunk_index: int = Field(ge=0)

    text: str = Field(min_length=1)

    token_count: int = Field(ge=1)

    token_start: int = Field(ge=0)

    token_end: int = Field(gt=0)

    @model_validator(mode="after")
    def validate_chunk(self) -> "DocumentChunk":
        if not self.text.strip():
            raise ValueError(
                "Chunk text must not be blank."
            )

        if self.token_end <= self.token_start:
            raise ValueError(
                "Invalid chunk token boundaries."
            )

        return self
