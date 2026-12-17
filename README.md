# Agentic AI Business Intelligence Platform

![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![Next.js](https://img.shields.io/badge/Next.js-Frontend-black)
![Gemini](https://img.shields.io/badge/AI-Gemini-4285F4)
![DuckDB](https://img.shields.io/badge/DuckDB-Analytics-FFF000)
![Tests](https://img.shields.io/badge/Backend_Tests-2136_Passed-brightgreen)
![Status](https://img.shields.io/badge/Status-Active_Development-orange)

## Overview

An AI-powered business intelligence platform that enables users to upload business datasets, explore interactive dashboards and ask analytical questions in natural language.

The platform translates business questions into validated SQL queries, executes them against an analytical database and generates human-readable business insights.

The project demonstrates practical full-stack AI engineering, data engineering, LLM integration, secure tool execution and enterprise-oriented application development.

## Core Capabilities

- CSV ingestion, validation and dataset management.
- Automatic database schema discovery.
- Interactive business KPI dashboards.
- Revenue analysis by region and product.
- Natural language to SQL generation using Gemini.
- Zero-shot and few-shot prompting.
- SQL validation and restricted query execution.
- AI-generated business explanations.
- Query results, generated SQL and execution statistics.
- Responsive web interface with dataset-scoped analysis history.

## Architecture

```mermaid
flowchart TD
    A[User] --> B[Next.js Frontend]
    B --> C[FastAPI Backend]
    C --> D[Dataset Ingestion and Schema Discovery]
    D --> E[Gemini LLM]
    E --> F[SQLGlot Validation]
    F --> G[Restricted DuckDB Execution]
    G --> H[Business Explanation Service]
    H --> C
    C --> B
```

The LLM generates analytical queries and explanations, while DuckDB performs numerical calculations. Generated SQL must pass backend validation before execution.

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | Next.js, React, TypeScript |
| UI and visualization | Tailwind CSS, shadcn/ui, Plotly.js |
| Backend | Python, FastAPI, Pydantic, Uvicorn |
| Artificial intelligence | Gemini, Google GenAI SDK, Prompt Engineering |
| Data engineering | Pandas, DuckDB |
| AI security | SQLGlot, Schema Validation, Restricted SQL Execution |
| Testing | Pytest, Pytest-cov, Vitest, ESLint |
| Development | Linux, Git, GitHub, uv, npm |

## Example Analysis

**Business question:** What is the total revenue?

**AI-generated SQL:**

```sql
SELECT SUM(revenue) AS total_revenue
FROM "sales";
```

**Verified result:** 33,820

A successful live frontend analysis produced the following measurements:

| Metric | Result |
|---|---:|
| Dataset records | 20 |
| Dataset columns | 10 |
| Total revenue | 33,820 |
| Total profit | 9,000 |
| Profit margin | 26.61% |
| AI response time | 7.16 seconds |
| SQL execution time | 3.32 milliseconds |

These results were obtained using the included synthetic sales dataset and Gemini 3.5 Flash Lite.

## Project Structure

```text
Agentic-ai-business-intelligence/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   ├── core/
│   │   ├── schemas/
│   │   ├── services/
│   │   └── main.py
│   ├── tests/
│   ├── requirements.txt
│   └── requirements-dev.txt
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── context/
│   │   ├── lib/
│   │   └── types/
│   └── package.json
├── data/
│   └── samples/
├── .env.example
├── .gitignore
└── README.md
```

## Getting Started

### Prerequisites

- Python 3.12
- Node.js 22
- npm
- uv
- Gemini API key

### Backend

```bash
git clone https://github.com/komolafetemitope14/Agentic-ai-business-intelligence.git

cd Agentic-ai-business-intelligence

uv venv --python 3.12

source .venv/bin/activate

uv pip install -r backend/requirements-dev.txt

cp .env.example .env
```

Configure your Gemini API key and model in `.env`.

Start the backend:

```bash
python -m uvicorn backend.app.main:app --reload
```

Backend API: http://127.0.0.1:8000

API documentation: http://127.0.0.1:8000/docs

### Frontend

In a separate terminal:

```bash
cd Agentic-ai-business-intelligence/frontend

npm ci

npm run dev -- --hostname 127.0.0.1 --port 3001
```

Application: http://127.0.0.1:3001

The frontend connects to the local backend through a Next.js reverse proxy.

Upload `data/samples/sales.csv` through the Datasets page to explore the platform.

## Testing and Reliability

- 2,136 backend automated tests passed at the Phase 3 milestone.
- Approximately 96% backend branch-aware test coverage at that milestone.
- Live Gemini integration verified.
- End-to-end AI analysis through the frontend verified.
- TypeScript and ESLint validation passed.
- Frontend automated testing and production build verification in progress.

Run backend tests:

```bash
GEMINI_API_KEY="" OPENAI_API_KEY="" \
python -m pytest backend/tests/ -q
```

## Security and Responsible AI

The platform implements:

- Read-only SQL query validation.
- Restricted database execution.
- Query timeouts and result limits.
- Schema and input validation.
- Environment-based secret management.
- Sanitized error handling.
- External AI processing acknowledgement.

Use synthetic or non-sensitive datasets during development. Questions, schema information and selected analytical results may be transmitted to Gemini.

Authentication, authorization and production-grade security hardening remain planned improvements.

## Development Roadmap

| Phase | Milestone | Status |
|---|---|---|
| 1 | Project foundation and backend setup | Completed |
| 2 | Data ingestion and business analytics | Completed |
| 3 | Secure AI Text-to-SQL engine | Completed |
| 4 | Interactive frontend and AI analyst | In progress |
| 5 | Retrieval-Augmented Generation (RAG) | Planned |
| 6 | Agentic workflows and MCP integration | Planned |
| 7 | AI evaluation and observability | Planned |
| 8 | Security, deployment and production readiness | Planned |

**Current milestone:** Frontend testing, reliability improvements and production build validation.

## Author

**Temitope Komolafe**

Building practical expertise in AI engineering, agentic systems, enterprise AI integration and Forward Deployed Engineering.

GitHub: [komolafetemitope14](https://github.com/komolafetemitope14)
