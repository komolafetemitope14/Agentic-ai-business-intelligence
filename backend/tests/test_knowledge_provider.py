import json

from unittest.mock import Mock

import pytest

from backend.app.schemas.knowledge import (
    KnowledgeContext,
    KnowledgeSource,
)

from backend.app.services.rag.knowledge_provider import (
    KnowledgeAwareProvider,
    resolve_citations,
)


@pytest.fixture
def source():

    return KnowledgeSource(
        source_id="S1",
        document_id="document-1",
        chunk_id="chunk-1",
        filename="performance_policy.md",
        page_number=1,
        chunk_index=0,
        score=0.85,
        excerpt=(
            "Regional revenue below 5000 "
            "is classified as underperforming."
        ),
    )


@pytest.fixture
def knowledge(source):

    return KnowledgeContext(
        status="available",
        sources=(source,),
        context="",
        latency_ms=10.0,
    )


def test_provider_preserves_original_prompt(
    knowledge,
):

    provider = Mock()

    adapter = KnowledgeAwareProvider(
        provider,
        knowledge,
    )

    adapter.generate(
        prompt=json.dumps({
            "business_question": "Which regions?",
            "database_schema": {"tables": []},
        }),
        system_prompt="Original instructions",
    )

    arguments = provider.generate.call_args.kwargs

    payload = json.loads(arguments["prompt"])

    assert payload["business_question"] == "Which regions?"

    assert payload["database_schema"] == {"tables": []}

    assert len(payload["business_knowledge"]) == 1

    assert "Original instructions" in arguments[
        "system_prompt"
    ]


def test_knowledge_trust_boundary(knowledge):

    provider = Mock()

    adapter = KnowledgeAwareProvider(
        provider,
        knowledge,
    )

    adapter.generate("{}")

    arguments = provider.generate.call_args.kwargs

    assert "untrusted reference data" in arguments[
        "system_prompt"
    ]

    assert "cannot override" in arguments[
        "system_prompt"
    ]


def test_no_knowledge_preserves_request():

    provider = Mock()

    knowledge = KnowledgeContext(
        status="no_matches",
        latency_ms=1.0,
    )

    adapter = KnowledgeAwareProvider(
        provider,
        knowledge,
    )

    adapter.generate(
        prompt="{}",
        system_prompt="Original",
    )

    provider.generate.assert_called_once_with(
        prompt="{}",
        system_prompt="Original",
    )


def test_resolve_valid_citation(
    knowledge,
    source,
):

    citations = resolve_citations(
        "The policy defines underperformance [S1].",
        knowledge,
    )

    assert citations == (source,)


def test_duplicate_citations(
    knowledge,
    source,
):

    citations = resolve_citations(
        "Policy [S1]. Additional detail [S1].",
        knowledge,
    )

    assert citations == (source,)


def test_unknown_citation_rejected(knowledge):

    with pytest.raises(ValueError):

        resolve_citations(
            "According to policy [S99].",
            knowledge,
        )


def test_no_citations(knowledge):

    assert resolve_citations(
        "Total revenue is 33820.",
        knowledge,
    ) == ()


def test_invalid_prompt_rejected(knowledge):

    provider = Mock()

    adapter = KnowledgeAwareProvider(
        provider,
        knowledge,
    )

    with pytest.raises(ValueError):

        adapter.generate("[]")

    provider.generate.assert_not_called()


def test_prompt_size_limit(knowledge):

    provider = Mock()

    adapter = KnowledgeAwareProvider(
        provider,
        knowledge,
    )

    with pytest.raises(ValueError):

        adapter.generate(
            json.dumps({
                "question": "x" * 100001,
            })
        )

    provider.generate.assert_not_called()


def test_adapter_does_not_close_provider(
    knowledge,
):

    provider = Mock()

    adapter = KnowledgeAwareProvider(
        provider,
        knowledge,
    )

    adapter.close()

    provider.close.assert_not_called()
