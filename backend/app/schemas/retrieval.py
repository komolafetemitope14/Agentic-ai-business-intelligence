from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)


class RetrievedChunk(BaseModel):
    """Retrieved business knowledge with source metadata."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
    )

    chunk_id: str = Field(min_length=1)

    document_id: str = Field(min_length=1)

    filename: str = Field(min_length=1)

    page_number: int = Field(ge=1)

    chunk_index: int = Field(ge=0)

    text: str = Field(min_length=1)

    score: float = Field(
        ge=-1.0,
        le=1.0,
    )


class RetrievalResult(BaseModel):
    """Ranked semantic retrieval results."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
    )

    question: str = Field(
        min_length=1,
        max_length=2000,
    )

    matches: tuple[RetrievedChunk, ...]

    top_k: int = Field(
        ge=1,
        le=20,
    )

    score_threshold: float = Field(
        ge=0.0,
        le=1.0,
    )

    latency_ms: float = Field(ge=0)

    @property
    def count(self) -> int:
        return len(self.matches)
