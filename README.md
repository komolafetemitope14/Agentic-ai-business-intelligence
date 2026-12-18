# Agentic AI Business Intelligence Platform

![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![Next.js](https://img.shields.io/badge/Next.js-Frontend-black)
![Gemini](https://img.shields.io/badge/AI-Gemini-4285F4)
![LangGraph](https://img.shields.io/badge/Agent-LangGraph-green)
![MCP](https://img.shields.io/badge/Protocol-MCP-purple)
![Tests](https://img.shields.io/badge/Tests-2368_Passed-brightgreen)

## Overview

An agentic AI business intelligence platform that transforms business
datasets and organizational knowledge into analytical insights,
interactive dashboards and evidence-linked management reports.

The platform combines secure Text-to-SQL, Retrieval-Augmented
Generation (RAG), LLM-powered planning, LangGraph orchestration
and Model Context Protocol (MCP) tool execution.

## Core Capabilities

- CSV ingestion, validation and automatic schema discovery.
- Interactive KPI dashboards and revenue visualization.
- Secure natural language to SQL analysis using Gemini and DuckDB.
- Semantic retrieval of business policies with source citations.
- Multi-step agent planning and validated tool execution.
- Local LangGraph and MCP execution modes.
- Evidence-linked management reports and recommendations.
- Execution traces, token usage and latency measurements.
- CPU and CUDA-selectable embedding processing.

## Architecture

```mermaid
flowchart TD
    U[User] --> F[Next.js Frontend]
    F --> A[FastAPI Backend]

    A --> D[Dataset Management and Analytics]
    A --> Q[AI Analyst]
    A --> P[Gemini Agent Planner]

    P --> V[Validated Execution Plan]
    V --> L[LangGraph Workflow]
    V --> M[MCP Client and Server]

    L --> T[Registered Analytical Tools]
    M --> T

    Q --> S[Text-to-SQL and SQL Validation]
    T --> S
    T --> B[Deterministic Business Analytics]
    T --> R[RAG Knowledge Retrieval]

    R --> K[(Qdrant Vector Store)]
    R --> S
    S --> DB[(DuckDB)]
    B --> DB

    T --> G[Evidence-linked Management Report]
    G --> F
    Q --> F
    D --> F
```

DuckDB performs numerical calculations, while Gemini generates
analytical queries and execution plans. Management reports are
assembled deterministically from tool results.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS, Plotly.js |
| Backend | Python, FastAPI, Pydantic |
| AI | Gemini, Google GenAI SDK |
| Agent orchestration | LangGraph, LangChain |
| Tool integration | Model Context Protocol |
| Analytics | Pandas, DuckDB, SQLGlot |
| RAG | LlamaIndex, Qdrant, Sentence Transformers, PyMuPDF |
| ML acceleration | PyTorch, CPU, CUDA |
| Testing | Pytest, Vitest, ESLint |
| Development | Linux, Git, GitHub, uv, npm |

## Example Agent Workflow

**Objective:** Prepare a management report covering overall
business performance, regional revenue and product revenue.

The agent generates and executes a validated plan:

1. Calculate overall business metrics.
2. Analyze regional revenue.
3. Analyze product revenue.
4. Assemble an evidence-linked management report.

Verified results using the synthetic sales dataset:

| Business Metric | Result |
|---|---:|
| Total revenue | 33,820 |
| Total profit | 9,000 |
| Total orders | 20 |
| Units sold | 77 |
| Profit margin | 26.61% |
| Leading region | Lagos — 14,110 |
| Leading product | Laptop — 14,400 |

Both LangGraph and MCP execution produced matching analytical results.

## Evaluation and Reliability

| Metric | Verified Result |
|---|---:|
| Backend automated tests | 2,336 passed |
| Frontend automated tests | 32 passed |
| Total automated tests | 2,368 passed |
| Retrieval Hit@1 and Hit@3 | 100% |
| Mean Reciprocal Rank | 1.0 |
| Mean retrieval latency | 10.254 ms |
| LangGraph workflow execution | 77.40 ms |
| MCP workflow execution | 97.05 ms |
| Production frontend build | Passed |

Retrieval results were measured on a ten-question synthetic benchmark.
Workflow measurements are from individual live demonstrations
and exclude LLM planning time.

CPU execution is verified. CUDA execution requires validation on
compatible NVIDIA GPU hardware.

## Getting Started

### Backend

Requirements: Python 3.12, uv and a Gemini API key.

```bash
git clone -b develop https://github.com/komolafetemitope14/Agentic-ai-business-intelligence.git

cd Agentic-ai-business-intelligence

uv venv --python 3.12
source .venv/bin/activate

uv pip install -r backend/requirements-cpu.txt
uv pip install -r backend/requirements-dev.txt

cp .env.example .env
```

Configure the Gemini API key in `.env`.

Download the embedding model if necessary and index the synthetic
knowledge documents:

```bash
EMBEDDING_LOCAL_FILES_ONLY=false \
python -m backend.scripts.index_knowledge
```

Start the backend:

```bash
LANGSMITH_TRACING=false \
python -m uvicorn backend.app.main:app --reload
```

API documentation: http://127.0.0.1:8000/docs

### Optional CUDA Installation

On a compatible NVIDIA GPU system, install the CUDA profile instead
of the CPU profile in a fresh virtual environment.

Select the official PyTorch CUDA wheel index compatible with the
target hardware and driver, then run:

```bash
uv pip install -r backend/requirements-cuda.txt \
    --index-url <compatible-pytorch-cuda-index>

uv pip install -r backend/requirements-dev.txt
```

Replace the index placeholder with the appropriate actual URL.

Verify CUDA availability:

```bash
python -c "import torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name(0))"
```

Set `EMBEDDING_DEVICE=cuda` in `.env` to explicitly select CUDA,
or use `auto` for automatic device selection.

### Frontend

Requires Node.js 22 and npm.

```bash
cd frontend

npm ci

npm run dev -- --hostname 127.0.0.1 --port 3001
```

Application: http://127.0.0.1:3001

Upload `data/samples/sales.csv`, then explore the Overview,
AI Analyst and Agent Workspace pages.

### Testing

Backend tests, from the repository root:

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
GEMINI_API_KEY="" OPENAI_API_KEY="" \
LANGSMITH_TRACING=false \
python -m pytest backend/tests/ -q
```

The embedding model must already be cached for offline RAG tests.

Frontend tests:

```bash
cd frontend
npm test
npm run typecheck
npm run lint
npm run build
```

## Security and Responsible AI

The platform implements read-only SQL validation, restricted query
execution, schema validation, bounded agent plans, tool permissions,
external AI processing consent and sanitized error handling.

Retrieved documents are treated as untrusted reference data.

Use synthetic or non-sensitive data during development.
Dataset information and retrieved knowledge may be transmitted to
external AI providers when authorized.

Production authentication, authorization, observability and
deployment hardening remain planned improvements.

## Roadmap

| Phase | Milestone | Status |
|---|---|---|
| 1–4 | Foundation, analytics, Text-to-SQL and frontend | Completed |
| 5 | Retrieval-Augmented Generation | Completed |
| 6 | Agentic workflows and MCP | Completed |
| 7 | AI evaluation and observability | Next |
| 8 | Security and production deployment | Planned |

## Author

**Temitope Komolafe**

AI Engineering · Agentic Systems · Enterprise AI Integration ·
Forward Deployed Engineering

[GitHub](https://github.com/komolafetemitope14)
