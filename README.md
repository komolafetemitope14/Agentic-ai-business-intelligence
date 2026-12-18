# Agentic AI Business Intelligence Platform

![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=for-the-badge&logo=typescript&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-DuckDB-FFD700?style=for-the-badge&logo=duckdb&logoColor=black)
![CSS](https://img.shields.io/badge/CSS-663399?style=for-the-badge)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-000000?style=for-the-badge&logo=nextdotjs&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-2464%20Passed-success?style=for-the-badge)
![Status](https://img.shields.io/badge/Status-Active%20Development-blue?style=for-the-badge)

## Overview

An end-to-end AI-powered business intelligence platform
that transforms natural language questions into validated
SQL queries, interactive analytics, knowledge-grounded
insights and evidence-linked management reports.

Built to demonstrate practical AI engineering,
agentic systems, data engineering and enterprise
AI integration.

## Core Capabilities

- CSV ingestion and interactive business dashboards.
- Natural language to SQL with restricted execution.
- Retrieval-Augmented Generation (RAG) with citations.
- Multi-step agent workflows powered by LangGraph.
- Model Context Protocol (MCP) tool execution.
- Evidence-linked management reports.
- AI evaluation, performance benchmarking and observability.
- CPU and configurable CUDA embedding execution.

## Architecture

```mermaid
flowchart TD
    A[Next.js Frontend] --> B[FastAPI Backend]
    B --> C[AI Analyst]
    B --> D[Agent Workflow]
    B --> E[Business Analytics]

    C --> F[Gemini LLM]
    C --> G[SQL Validation]
    G --> H[DuckDB]

    C --> I[RAG Retrieval]
    I --> J[LlamaIndex]
    J --> K[Qdrant]
    I --> L[Local Embeddings]

    D --> M[LangGraph]
    D --> N[MCP Tools]
    M --> E
    N --> E
    E --> H

    O[Evaluation Framework] --> P[LangSmith]
```

## Technology Stack

| Layer | Technologies |
|---|---|
| Programming languages | Python, TypeScript, SQL |
| Frontend | Next.js, React, Tailwind CSS, Plotly.js |
| Backend | FastAPI, Pydantic, Uvicorn |
| Large language models | Gemini, Google GenAI SDK |
| Data engineering | Pandas, DuckDB |
| RAG | LlamaIndex, Qdrant, Sentence Transformers |
| Machine learning | PyTorch, Hugging Face Transformers |
| Hardware acceleration | CPU, NVIDIA CUDA configuration |
| Agent orchestration | LangGraph, LangChain |
| Tool integration | Model Context Protocol (MCP) |
| Observability | LangSmith |
| Testing | Pytest, Vitest, ESLint |
| Development | Git, GitHub, Linux, uv, npm |

## Evaluation and Reliability

| Metric | Result |
|---|---:|
| Backend automated tests | 2,432 passed |
| Frontend automated tests | 32 passed |
| Total automated tests | 2,464 passed |
| Reference SQL execution | 8/8 |
| Live SQL evaluation sample | 1/1 |
| RAG retrieval and abstention | 11/11 |
| Retrieval Hit@1 | 100% |
| Retrieval Hit@3 | 100% |
| LangGraph reference workflows | 3/3 |
| MCP reference workflows | 3/3 |
| LangSmith trace export | Verified |
| Production frontend build | Passed |

Results reflect the synthetic evaluation benchmark and
the development environment. Reference replay results
do not establish general live LLM accuracy.

See the [AI Evaluation Report](docs/evaluation.md)
for methodology, performance measurements and limitations.

## Example Business Analysis

Using the included synthetic sales dataset:

| Business metric | Result |
|---|---:|
| Total revenue | 33,820 |
| Total profit | 9,000 |
| Total orders | 20 |
| Units sold | 77 |
| Profit margin | 26.61% |
| Leading region | Lagos |
| Leading product | Laptop |

The database calculates numerical results, while the
AI model generates analytical queries and explanations.

## Project Structure

```text
Agentic-ai-business-intelligence/
├── backend/
│   ├── app/
│   ├── evaluation/
│   ├── scripts/
│   └── tests/
├── frontend/
│   ├── src/
│   └── tests/
├── data/
│   ├── samples/
│   └── evaluation/
├── docs/
│   └── evaluation.md
├── .env.example
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.12
- Node.js 22
- uv and npm
- Gemini API key for live AI analysis

### Backend

```bash
git clone https://github.com/komolafetemitope14/Agentic-ai-business-intelligence.git

cd Agentic-ai-business-intelligence

uv venv --python 3.12

source .venv/bin/activate

uv pip install -r backend/requirements-cpu.txt

uv pip install -r backend/requirements-dev.txt

cp .env.example .env
```

Configure your API credentials in `.env`.

Start the backend:

```bash
python -m uvicorn backend.app.main:app --reload
```

- Backend: http://127.0.0.1:8000
- API documentation: http://127.0.0.1:8000/docs

### Frontend

In a separate terminal:

```bash
cd Agentic-ai-business-intelligence/frontend

npm ci

npm run dev -- --hostname 127.0.0.1 --port 3001
```

Open http://127.0.0.1:3001 and upload
`data/samples/sales.csv`.

The RAG features additionally require the embedding
model and an initialized knowledge index.

## Security and Responsible AI

- Read-only SQL validation and restricted execution.
- Schema validation and bounded query results.
- Dataset-scoped analytical workflows.
- Environment-based credential management.
- External AI processing acknowledgement.
- Metadata-only evaluation trace export.

Use synthetic or non-sensitive data during development.

Production authentication, authorization and security
hardening remain under development.

## Development Roadmap

| Phase | Milestone | Status |
|---|---|---|
| 1 | Project foundation | Completed |
| 2 | Data ingestion and analytics | Completed |
| 3 | Secure Text-to-SQL | Completed |
| 4 | Interactive frontend | Completed |
| 5 | Retrieval-Augmented Generation | Completed |
| 6 | Agent workflows and MCP | Completed |
| 7 | Evaluation and observability | Completed |
| 8 | Security and production deployment | Next |

Current limitations include limited live benchmark
coverage, unverified CUDA hardware execution and
unmeasured production-scale performance.

## Author

**Temitope Komolafe**

Focused on AI Engineering, Agentic Systems,
Enterprise AI Integration and Forward Deployed Engineering.

[GitHub](https://github.com/komolafetemitope14)
