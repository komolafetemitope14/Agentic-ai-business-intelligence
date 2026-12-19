import json

from time import perf_counter

from backend.app.schemas.knowledge import (
    KnowledgeContext,
    KnowledgeSource,
)

from backend.app.services.rag.llama_retriever import (
    BusinessKnowledgeRetriever,
)


class KnowledgeContextError(Exception):
    """Represent knowledge context preparation failures."""


class KnowledgeContextBuilder:
    """Prepare bounded business knowledge for AI prompts."""

    MAX_CONTEXT_CHARACTERS = 12000

    MAX_EXCERPT_CHARACTERS = 4000

    def __init__(
        self,
        retriever: BusinessKnowledgeRetriever,
    ) -> None:

        self.retriever = retriever

    @staticmethod
    def _serialize(
        sources: list[KnowledgeSource],
    ) -> str:

        return json.dumps(
            {
                "business_knowledge": [
                    source.model_dump(mode="json")
                    for source in sources
                ],
            },
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )

    def build(
        self,
        question: str,
    ) -> KnowledgeContext:

        started = perf_counter()

        try:
            nodes = self.retriever.retrieve(question)

            sources = []

            seen = set()

            context = ""

            for item in nodes:

                node = item.node

                metadata = node.metadata

                chunk_id = metadata["chunk_id"]

                if chunk_id in seen:
                    continue

                if item.score is None:
                    continue

                excerpt = node.text.strip()

                if not excerpt:
                    continue

                if (
                    len(excerpt)
                    > self.MAX_EXCERPT_CHARACTERS
                ):
                    continue

                source = KnowledgeSource(
                    source_id=f"S{len(sources) + 1}",
                    document_id=metadata["document_id"],
                    chunk_id=chunk_id,
                    filename=metadata["filename"],
                    page_number=metadata["page_number"],
                    chunk_index=metadata["chunk_index"],
                    score=float(item.score),
                    excerpt=excerpt,
                )

                candidate = self._serialize(
                    [*sources, source]
                )

                if (
                    len(candidate)
                    > self.MAX_CONTEXT_CHARACTERS
                ):
                    continue

                sources.append(source)

                seen.add(chunk_id)

                context = candidate

            return KnowledgeContext(
                status=(
                    "available"
                    if sources
                    else "no_matches"
                ),
                sources=tuple(sources),
                context=context,
                latency_ms=round(
                    (perf_counter() - started) * 1000,
                    3,
                ),
            )

        except Exception as error:
            raise KnowledgeContextError(
                "Unable to prepare business knowledge."
            ) from error
