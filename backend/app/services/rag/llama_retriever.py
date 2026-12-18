from llama_index.core.retrievers import (
    BaseRetriever,
)

from llama_index.core.schema import (
    NodeWithScore,
    QueryBundle,
    TextNode,
)

from backend.app.services.rag.retrieval import (
    RetrievalService,
)


class BusinessKnowledgeRetriever(BaseRetriever):
    """Adapt our semantic retrieval service to LlamaIndex."""

    def __init__(
        self,
        retrieval_service: RetrievalService,
        top_k: int | None = None,
        score_threshold: float | None = None,
    ) -> None:

        super().__init__()

        self.retrieval_service = retrieval_service

        self.top_k = top_k

        self.score_threshold = score_threshold

    def _retrieve(
        self,
        query_bundle: QueryBundle,
    ) -> list[NodeWithScore]:

        result = self.retrieval_service.retrieve(
            question=query_bundle.query_str,
            top_k=self.top_k,
            score_threshold=self.score_threshold,
        )

        nodes = []

        for match in result.matches:

            node = TextNode(
                id_=match.chunk_id,
                text=match.text,
                metadata={
                    "document_id": match.document_id,
                    "chunk_id": match.chunk_id,
                    "filename": match.filename,
                    "page_number": match.page_number,
                    "chunk_index": match.chunk_index,
                },
            )

            nodes.append(
                NodeWithScore(
                    node=node,
                    score=match.score,
                )
            )

        return nodes
