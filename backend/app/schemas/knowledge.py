from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
)


class KnowledgeSource(BaseModel):
    """Identify a retrieved business knowledge source."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
        allow_inf_nan=False,
    )

    source_id: str = Field(min_length=1)

    document_id: str = Field(min_length=1)

    chunk_id: str = Field(min_length=1)

    filename: str = Field(min_length=1)

    page_number: int = Field(ge=1)

    chunk_index: int = Field(ge=0)

    score: float = Field(
        ge=-1.0,
        le=1.0,
    )

    excerpt: str = Field(
        min_length=1,
        max_length=4000,
    )


class KnowledgeContext(BaseModel):
    """Bounded business knowledge for AI analysis."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
    )

    status: Literal[
        "available",
        "no_matches",
    ]

    sources: tuple[KnowledgeSource, ...] = ()

    context: str = Field(
        default="",
        max_length=12000,
    )

    latency_ms: float = Field(ge=0)


class KnowledgeIndexResult(BaseModel):
    """Summarize business document indexing."""

    model_config = ConfigDict(
        frozen=True,
        strict=True,
        extra="forbid",
    )

    document_count: int = Field(ge=0)

    chunk_count: int = Field(ge=0)

    processed_points: int = Field(ge=0)

    stored_vectors: int = Field(ge=0)

    embedding_model: str

    device: Literal["cpu", "cuda"]

    latency_ms: float = Field(ge=0)
