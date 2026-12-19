# Agentic AI Business Intelligence Platform

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-Frontend-3178C6?logo=typescript&logoColor=white)
![Gemini](https://img.shields.io/badge/Gemini-LLM-4285F4)
![Docker](https://img.shields.io/badge/Docker-Deployment-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/Tests-2567_passed-brightgreen)

An end-to-end AI business intelligence application that transforms business datasets and organizational knowledge into analytical insights, interactive dashboards and evidence-linked management reports.

Built to demonstrate **AI engineering, Solutions Architecture and Forward Deployed Engineering** through a working full-stack system that integrates data processing, language models, retrieval, agentic workflows, security and deployment.

![Business intelligence dashboard displaying revenue, profit, orders and interactive revenue charts](docs/images/overview-kpis.png)

## Core capabilities

- **Data analytics:** CSV ingestion, automatic schema discovery, business KPIs and interactive dashboards.
- **Text-to-SQL:** Gemini generates SQL from natural-language questions. SQLGlot and backend validation restrict execution, while DuckDB performs deterministic calculations.
- **Retrieval-Augmented Generation (RAG):** Local embeddings and Qdrant retrieve relevant business definitions and policies with inspectable source citations.
- **Agentic workflows:** LangGraph and Model Context Protocol (MCP) execute registered analytical tools and produce evidence-linked management reports.
- **Authentication:** Auth0 sessions, backend JWT validation and user-specific dataset ownership.
- **Evaluation and deployment:** Versioned benchmarks, optional LangSmith metadata export, Docker Compose and GitHub Actions.

## System architecture

```mermaid
flowchart TD
    U[Business user] --> F[Next.js frontend]
    A[Auth0] <-->|Authentication| F
    F --> P[Server-side API proxy]
    P --> B[FastAPI: authentication and ownership]
    B --> DATA[Dataset ingestion and analytics]
    B --> Q[AI Analyst]
    B --> AG[Gemini agent planning]
    DOC[Business documents] --> EMB[Document chunking and local embeddings]
    EMB --> V[(Qdrant)]
    V --> R[Knowledge retrieval]
    R --> Q
    Q --> G[Gemini Text-to-SQL]
    G --> S[SQL validation]
    AG --> LG[LangGraph]
    AG --> M[MCP]
    LG --> T[Registered analytical tools]
    M --> T
    T --> R
    DATA --> D[(DuckDB)]
    S --> D
    T --> D
    D --> O[Verified results and tool evidence]
    R --> O
    O --> REP[Explanations and management reports]
```

[View the full architecture image](docs/images/architecture.png).

The architecture separates AI reasoning from numerical execution. The model generates a query or plan; validated backend services perform the actual analytics. RAG supplies business context, while authentication and dataset ownership checks control access.

## How the AI works

**1. Secure Text-to-SQL.** The AI Analyst receives a question, prepares schema context and generates SQL. The backend validates tables, columns and permitted operations before query execution.

For example, *"What is the total revenue?"* generated:

```sql
SELECT SUM(revenue) AS total_revenue FROM sales;
```

Verified result: **33,820**.

**2. Knowledge-grounded analytics.** Markdown, text and PDF documents are extracted, split into token-aware chunks and embedded using `sentence-transformers/all-MiniLM-L6-v2`. LlamaIndex and Qdrant retrieve relevant knowledge for the AI prompt. The demonstration index contains three documents and seven 384-dimensional vectors.

For *"Which regions are underperforming according to our business performance policy?"*, the retrieved synthetic policy specifies a revenue threshold below 5,000. Validated SQL returned:

| Region | Revenue |
|---|---:|
| Port Harcourt | 3,700 |
| Ibadan | 4,280 |

**3. Agentic execution.** Gemini converts a business objective into a bounded execution plan. LangGraph or the local MCP integration invokes approved analytics tools. The reporting layer generates findings linked to actual tool results, rather than relying on invented numerical conclusions.

![Completed LangGraph workflow showing a successful management report and evidence-linked findings](docs/images/langgraph-report.png)

The same management-report objective was successfully tested in both execution modes using three tools: business metrics, regional revenue and product revenue.

[View agent execution evidence and telemetry](docs/images/agent-execution-plan.png).

## Technology stack

| Layer | Technologies |
|---|---|
| Languages | Python, TypeScript, SQL, Bash, YAML |
| Frontend | Next.js, React, Tailwind CSS, shadcn/ui, Plotly.js |
| Backend and data | FastAPI, Pydantic, Pandas, DuckDB, SQLGlot |
| AI and RAG | Gemini, LlamaIndex, Sentence Transformers, PyTorch, Qdrant, PyMuPDF |
| Agents and observability | LangGraph, LangChain Core, MCP, LangSmith |
| Identity and infrastructure | Auth0, Docker, Docker Compose, GitHub Actions |
| Testing | Pytest, Vitest, TypeScript, ESLint |

## Verified results

The included synthetic sales dataset contains 20 records and 10 columns.

| Business metric | Result |
|---|---:|
| Total revenue | 33,820 |
| Total profit | 9,000 |
| Profit margin | 26.61% |
| Orders / units sold | 20 / 77 |
| Leading region | Lagos — 14,110 |
| Leading product | Laptop — 14,400 |

| Evaluation | Observed result |
|---|---|
| Backend and frontend automated tests | 2,523 + 44 = **2,567 passed** |
| SQL reference replay | 8/8 correct; one live benchmark case also passed |
| RAG retrieval and abstention | 11/11 cases; Hit@1 and Hit@3: 100% on 10 retrieval cases |
| Agent reference replay | 6/6 evaluations across both execution modes |
| Live authenticated AI workflows | Text-to-SQL with RAG, LangGraph and MCP verified |
| Docker deployment | Both services healthy |
| Frontend quality | TypeScript and production build passed; ESLint had zero errors and one navigation warning |

Reference replay verifies application execution, not general LLM accuracy. The small synthetic benchmark and individual live demonstrations are not evidence of enterprise-scale performance. See [evaluation documentation](docs/evaluation.md) for methodology and reproducibility.

## Getting started

### Local Docker demonstration

Requires Docker and Docker Compose. The base demonstration runs without authentication or paid AI calls.

```bash
git clone https://github.com/komolafetemitope14/Agentic-ai-business-intelligence.git
cd Agentic-ai-business-intelligence
docker compose build

# Prepare the knowledge index before starting the backend.
docker compose run --rm --no-deps \
    -e HF_HUB_OFFLINE=0 \
    -e TRANSFORMERS_OFFLINE=0 \
    -e EMBEDDING_LOCAL_FILES_ONLY=false \
    backend python -m backend.scripts.index_knowledge

docker compose up -d --wait --wait-timeout 180
```

Open [http://localhost:3002](http://localhost:3002) and upload `data/samples/sales.csv`. Initial indexing downloads the embedding model. Stop the stack with `docker compose stop` to preserve its volumes.

### Authenticated deployment and live AI

Follow the [Auth0 authentication guide](docs/authentication.md) to configure your own tenant, signing key and ignored environment files, start the authenticated Docker stack, and opt in to live Gemini requests. The authenticated stack uses a separate Compose project and persistent volumes. Stop the base demo first because both stacks use port 3002.

### Native development

Requires Python 3.12, uv, Node.js 22 and npm. From the repository root:

```bash
uv venv --python 3.12
source .venv/bin/activate
uv pip install -r backend/requirements-cpu.txt
uv pip install -r backend/requirements-dev.txt
```

Copy `.env.example` to `.env` if it does not already exist and configure provider credentials privately. Index the knowledge base with `EMBEDDING_LOCAL_FILES_ONLY=false python -m backend.scripts.index_knowledge`, then start the backend:

```bash
python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal, run `cd frontend && npm ci && npm run dev -- --hostname 127.0.0.1 --port 3001`.

## Security and limitations

The platform implements read-only SQL validation, restricted database execution, bounded requests, HTTP security headers, server-side token verification and backend-enforced dataset ownership. Two authenticated accounts were used to verify isolation.

Use synthetic or non-sensitive data. Selected questions, schema information, query results and retrieved excerpts may be transmitted to an external AI provider with user acknowledgement.

This is an authenticated **local demonstration**. CPU embeddings were verified on a ThinkPad T480; physical NVIDIA CUDA testing, public HTTPS deployment, automatic signing-key rotation, production identity management and independent security review remain future improvements.

## Project structure

```text
backend/         FastAPI, analytics, AI, security, evaluation and tests
frontend/        Next.js UI, authenticated API proxy and tests
data/            Synthetic sample data, knowledge documents and benchmark
docs/            Authentication, evaluation and demonstration images
scripts/         Authenticated Docker startup script
compose*.yaml    Docker Compose configurations
.github/         Continuous integration
```

## Author

**Temitope Komolafe** — AI Engineering · Cloud and Solutions Architecture · Forward Deployed Engineering

[GitHub](https://github.com/komolafetemitope14) | [License](LICENSE)
