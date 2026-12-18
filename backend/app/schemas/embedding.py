import math

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class EmbeddingVector(BaseModel):
    """Validated normalized embedding vector."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
    )

    values: tuple[float, ...] = Field(
        min_length=384,
        max_length=384,
    )

    @field_validator("values")
    @classmethod
    def validate_vector(
        cls,
        values: tuple[float, ...],
    ) -> tuple[float, ...]:
        if not all(
            math.isfinite(value)
            for value in values
        ):
            raise ValueError(
                "Embedding contains non-finite values."
            )

        norm = math.sqrt(
            sum(
                value * value
                for value in values
            )
        )

        if not math.isclose(
            norm,
            1.0,
            rel_tol=1e-5,
            abs_tol=1e-5,
        ):
            raise ValueError(
                "Embedding must have unit length."
            )

        return values


class EmbeddingBatch(BaseModel):
    """Embedding generation result and metadata."""

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        strict=True,
    )

    model_name: str

    device: str

    dimensions: int = Field(
        default=384,
        ge=384,
        le=384,
    )

    vectors: tuple[EmbeddingVector, ...] = Field(
        min_length=1,
        max_length=1000,
    )

    latency_ms: float = Field(ge=0)

    @property
    def count(self) -> int:
        return len(self.vectors)
