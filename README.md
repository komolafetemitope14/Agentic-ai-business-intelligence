# Agentic AI Business Intelligence Platform

![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![Next.js](https://img.shields.io/badge/Next.js-Frontend-black)
![Gemini](https://img.shields.io/badge/AI-Gemini-4285F4)
![RAG](https://img.shields.io/badge/RAG-Qdrant-red)
![Tests](https://img.shields.io/badge/Tests-2288_Passed-brightgreen)

## Overview

An AI-powered business intelligence platform that transforms business
datasets and organizational knowledge into actionable insights through
natural language questions, interactive dashboards, secure SQL execution
and Retrieval-Augmented Generation (RAG).

Built to demonstrate practical full-stack AI engineering, enterprise AI
integration and responsible analytical automation.

## Core Capabilities

- CSV ingestion, validation and automatic schema discovery.
- Interactive business dashboards and KPI visualization.
- AI-powered Text-to-SQL using Gemini.
- Validated, restricted SQL execution with DuckDB.
- Semantic retrieval of business policies and definitions.
- Knowledge-grounded analytical explanations with source citations.
- CPU and CUDA-selectable embedding processing.
- Query history, execution statistics and token usage monitoring.
- Knowledge abstention and graceful error handling.

## Architecture

```mermaid
flowchart TD
    A[User] --> B[Next.js Frontend]
    B --> C[FastAPI]
    C --> D[Dataset Schema]
    C --> E[RAG Retrieval]
    F[Business Documents] --> G[Document Chunking]
    G --> H[Sentence Transformers]
    H --> I[Qdrant Vector Store]
    I --> E
    D --> J[Gemini SQL Generation]
    E --> J
    J --> K[SQL Validation]
    K --> L[DuckDB Execution]
    L --> M[Business Explanation]
    E --> M
    M --> N[Results and Citations]
    N --> B
```

DuckDB performs numerical calculations. Retrieved documents provide
business definitions and policies, while the language model generates
queries and analytical explanations.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript, Tailwind CSS, Plotly.js |
| Backend | Python, FastAPI, Pydantic |
| LLM | Gemini, Google GenAI SDK |
| Analytics | Pandas, DuckDB, SQLGlot |
| RAG | LlamaIndex, Qdrant, Sentence Transformers, PyMuPDF |
| ML acceleration | PyTorch, CPU, CUDA support |
| Testing | Pytest, Vitest, ESLint |
| Development | Linux, Git, GitHub, uv, npm |

## Example Analysis

**Question:** Which regions are underperforming according to our
business performance policy?

The system retrieves a synthetic policy defining underperforming
regions as those generating revenue below 5,000, generates validated
SQL and returns:

| Region | Total Revenue |
|---|---:|
| Port Harcourt | 3,700 |
| Ibadan | 4,280 |

The explanation references the retrieved policy, including its
document name, page number and source citation.

## Evaluation and Reliability

| Metric | Verified Result |
|---|---:|
| Backend automated tests | 2,263 passed |
| Frontend automated tests | 25 passed |
| Retrieval benchmark questions | 10 |
| Retrieval Hit@1 | 100% |
| Retrieval Hit@3 | 100% |
| Mean Reciprocal Rank | 1.0 |
| Mean retrieval latency | 10.254 ms |
| Production frontend build | Passed |

Retrieval metrics were measured on a small synthetic knowledge base.
Actual performance varies with document content, hardware and workload.

CPU execution has been verified. CUDA support is implemented but
requires validation on compatible NVIDIA GPU hardware.

## Getting Started

### Backend

Requires Python 3.12, uv and a Gemini API key.

```bash
git clone -b develop https://github.com/komolafetemitope14/Agentic-ai-business-intelligence.git

cd Agentic-ai-business-intelligence

uv venv --python 3.12
source .venv/bin/activate

uv pip install -r backend/requirements-cpu.txt
uv pip install -r backend/requirements-dev.txt

cp .env.example .env
```

Configure your Gemini API key in `.env`.

Download the embedding model if it is not already cached and index
the demonstration knowledge documents:

```bash
EMBEDDING_LOCAL_FILES_ONLY=false \
python -m backend.scripts.index_knowledge
```

Start the backend:

```bash
python -m uvicorn backend.app.main:app --reload
```

API documentation: http://127.0.0.1:8000/docs

### Frontend

Requires Node.js 22 and npm.

In a separate terminal:

```bash
cd frontend

npm ci

npm run dev -- --hostname 127.0.0.1 --port 3001
```

Application: http://127.0.0.1:3001

Upload `data/samples/sales.csv` and enable business knowledge
in the AI Analyst workspace to explore RAG-powered analytics.

### Testing

Backend, from the project root:

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
GEMINI_API_KEY="" OPENAI_API_KEY="" \
python -m pytest backend/tests/ -q
```

Frontend:

```bash
cd frontend

npm test
npm run typecheck
npm run lint
npm run build
```

## Security and Responsible AI

The platform implements read-only SQL validation, restricted database
execution, input validation, bounded retrieval, source citation
resolution and environment-based secret management.

Retrieved documents are treated as untrusted reference data.

Use synthetic or non-sensitive data during development. Selected
dataset information and retrieved knowledge may be transmitted to
external AI providers.

Authentication, authorization and production security hardening
remain planned improvements.

## Development Roadmap

| Phase | Milestone | Status |
|---|---|---|
| 1 | Project foundation | Completed |
| 2 | Data ingestion and analytics | Completed |
| 3 | Secure Text-to-SQL | Completed |
| 4 | Interactive frontend | Completed |
| 5 | Retrieval-Augmented Generation | Completed |
| 6 | Agentic workflows and MCP | Next |
| 7 | AI evaluation and observability | Planned |
| 8 | Security and production deployment | Planned |

## Author

**Temitope Komolafe**

AI Engineering · Agentic Systems · Enterprise AI Integration ·
Forward Deployed Engineering

[GitHub](https://github.com/komolafetemitope14)
