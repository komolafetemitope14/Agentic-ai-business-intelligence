# AI Evaluation and Observability

## Overview

Benchmark version: 1.0.0

The evaluation framework measures analytical correctness,
knowledge retrieval quality, agent workflow reliability,
execution latency and recorded token consumption using
synthetic business data.

## Benchmark Results

| Evaluation | Passed | Total |
|---|---:|---:|
| Text-to-SQL reference replay | 8 | 8 |
| Live Text-to-SQL sample | 1 | 1 |
| RAG retrieval and abstention | 11 | 11 |
| LangGraph reference workflows | 3 | 3 |
| MCP reference workflows | 3 | 3 |

Reference replay tests validate deterministic execution
against expected results. They do not establish live
LLM accuracy across the entire benchmark.

## Retrieval Quality

Evaluated using three synthetic knowledge documents
and seven document chunks.

| Metric | Result |
|---|---:|
| Hit@1 | 100% |
| Hit@3 | 100% |
| Recall@3 | 100% |
| Mean reciprocal rank | 1.00 |
| Abstention accuracy | 100% |

The benchmark contains ten relevance questions and one
strict-threshold abstention case.

## Agent Evaluation

Both LangGraph and MCP execution modes completed
all three reference workflows successfully.

| Metric | LangGraph | MCP |
|---|---:|---:|
| Plan correctness | 100% | 100% |
| Workflow success | 100% | 100% |
| Tool result accuracy | 100% | 100% |
| Evidence validity | 100% | 100% |
| Report completion | 100% | 100% |

## Performance

Measurements recorded on a development machine
using CPU-based local embeddings.

| Component | Samples | Mean latency |
|---|---:|---:|
| Reference SQL evaluation | 8 | 40.618 ms |
| Reference SQL execution | 8 | 1.786 ms |
| RAG retrieval | 11 | 9.941 ms |
| LangGraph workflow execution | 3 | 62.307 ms |
| MCP workflow execution | 3 | 75.952 ms |
| Live SQL generation | 1 | 8037.054 ms |
| Live SQL execution | 1 | 1.353 ms |
| Live SQL evaluation | 1 | 8145.409 ms |

The small sample sizes do not support strong conclusions
about tail latency or comparative production performance.

P95 is reported only when at least 20 measurements
are available.

## Token Usage and Cost

The completed live SQL evaluation recorded 1,421 tokens.

Exact provider costs cannot be calculated from aggregate
token counts alone. Input and output token categories,
applicable pricing and provider billing records are needed.

Interrupted or unrecorded requests may also incur usage.

## Observability

LangSmith integration supports explicit export of
metadata-only evaluation records.

Verified capabilities:

- Authenticated trace submission.
- Benchmark and case identifiers.
- Execution mode and measured latency.
- Plan correctness and tool result accuracy.
- Evidence validity and report completion.
- Remote trace inspection.

One evaluation record was successfully submitted
and inspected in the LangSmith dashboard.

Automatic application-wide tracing is not enabled
by this evaluation exporter.

## Reproducing the Evaluations

Run commands from the repository root with the
Python virtual environment activated.

Local evaluation:

```bash
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export LANGSMITH_TRACING=false
export LANGCHAIN_TRACING_V2=false

python -m backend.scripts.evaluate_sql

python -m backend.scripts.evaluate_rag --device cpu

python -m backend.scripts.evaluate_agent --mode both
```

The embedding model must already be available locally.

Live evaluation requires explicit execution and
configured provider credentials.

Generated evaluation reports are stored under:

`data/processed/evaluation/`

These local artifacts are excluded from Git tracking.

## Limitations

- Evaluation datasets and policies are synthetic.
- Live Text-to-SQL benchmark coverage is limited.
- CUDA execution awaits compatible NVIDIA hardware.
- Exact provider billing costs remain unverified.
- Production-scale load testing remains outstanding.
- Authentication and authorization remain planned
  production-readiness improvements.
