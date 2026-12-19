# Agentic AI Business Intelligence

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-Frontend-3178C6?logo=typescript&logoColor=white)
![AI](https://img.shields.io/badge/AI-Gemini%20%7C%20RAG-4285F4)
![Tests](https://img.shields.io/badge/Tests-2567%20passed-brightgreen)

An end-to-end business intelligence platform that turns datasets and business knowledge into interactive dashboards, natural-language analytical queries and evidence-linked management reports.

The project demonstrates AI engineering, solutions architecture and forward deployed engineering principles: integrating AI with real application services, validating results, securing user data and evaluating system behaviour.

![Business intelligence dashboard with synthetic sales KPIs](docs/images/overview-kpis.png)

## Features

- **Business analytics:** Upload CSV datasets, inspect their schema, calculate KPIs and visualize revenue by region and product.
- **AI Analyst:** Ask natural-language questions and receive validated SQL, database results and business explanations.
- **Knowledge-grounded analysis (RAG):** Retrieve relevant business definitions and policies with traceable source references.
- **Agent Workspace:** Generate an execution plan, invoke registered analytical tools via LangGraph or MCP, and produce evidence-linked management reports.
- **Security and evaluation:** Auth0 authentication, dataset ownership, restricted SQL execution, automated benchmarks, optional LangSmith export and CI/CD.

## Architecture

```mermaid
flowchart TD
    U[Business user] --> F[Next.js frontend]
    F <-->|Sign-in and session| A[Auth0]
    F --> P[Server-side API proxy]
    P --> B[FastAPI: authentication and authorization]
    B --> Q[AI Analyst]
    B --> AG[Agent Workspace]
    B --> D[Dataset analytics]
    Q --> G[Gemini Text-to-SQL]
    G --> S[SQL validation]
    AG --> PL[Gemini planning]
    PL --> LG[LangGraph]
    PL --> M[MCP]
    LG --> T[Registered tools]
    M --> T
    S --> DB[(DuckDB)]
    D --> DB
    T --> DB
    DOC[Business documents] --> E[Chunking and local embeddings]
    E --> V[(Qdrant)]
    V --> R[Knowledge retrieval]
    R --> Q
    R --> T
    DB --> O[Results and evidence]
    O --> REP[Reports and explanations]
    REP --> F
```

[View the full architecture diagram](docs/images/architecture.png).

## How AI is implemented

| Component | How it works |
|---|---|
| Text-to-SQL | Gemini generates SQL using the dataset schema. SQLGlot and backend safeguards validate queries before DuckDB executes them. |
| RAG | Documents are chunked and embedded locally using Sentence Transformers. LlamaIndex and Qdrant retrieve business context for the AI prompt. |
| Agentic workflows | Gemini generates a bounded plan; LangGraph or MCP invokes approved analytics tools. Reports link findings to the tool evidence. |
| Evaluation | Reference replay, retrieval benchmarks and live scenarios assess query correctness, tool results, citations and latency. Selected evaluation metadata can be exported to LangSmith. |

The language model does not calculate financial totals itself. Numerical results come from database execution, while AI provides planning and interpretation.

For example, asking **"What is the total revenue?"** produces validated SQL:

```sql
SELECT SUM(revenue) AS total_revenue FROM sales;
```

The demonstration dataset returns **33,820**. With RAG enabled, the synthetic business policy also identifies Port Harcourt (3,700) and Ibadan (4,280) as below its 5,000 regional revenue threshold.

![Completed LangGraph agent workflow with an evidence-linked management report](docs/images/langgraph-report.png)

## Technology stack

| Layer | Technologies |
|---|---|
| Programming languages | Python, TypeScript, SQL, Bash |
| Frontend | Next.js, React, Tailwind CSS, Plotly.js |
| Backend and analytics | FastAPI, Pydantic, Pandas, DuckDB, SQLGlot |
| AI and retrieval | Gemini, LlamaIndex, Sentence Transformers, PyTorch, Qdrant |
| Agent orchestration | LangGraph, LangChain Core, Model Context Protocol (MCP) |
| Security and infrastructure | Auth0, Docker, Docker Compose, GitHub Actions |
| Testing and observability | Pytest, Vitest, LangSmith |

## Validation and results

The project was tested on a synthetic sales dataset containing 20 records and 10 columns.

| Verification | Result |
|---|---|
| Automated tests | 2,523 backend + 44 frontend = **2,567 passed** |
| SQL reference replay | 8/8 correct |
| RAG retrieval | 100% Hit@1 and Hit@3 on 10 synthetic retrieval questions |
| Agent reference replay | 6/6 evaluations across both execution modes |
| Live AI | Authenticated Text-to-SQL, RAG, LangGraph and MCP verified |
| Deployment | Local Docker services healthy |

Sample results include total revenue of **33,820**, profit of **9,000**, profit margin of **26.61%** and leading revenue region Lagos (**14,110**).

These are observed demonstration and benchmark results, not a guarantee of general model accuracy or production-scale performance. See the [evaluation guide](docs/evaluation.md) for methodology and reproducibility.

## Getting started

### Local Docker demonstration

Requires Docker and Docker Compose. The base demonstration does not require paid AI calls or authentication.

```bash
git clone https://github.com/komolafetemitope14/Agentic-ai-business-intelligence.git
cd Agentic-ai-business-intelligence
docker compose build

# Build the knowledge index (initial setup downloads the embedding model).
docker compose run --rm --no-deps \
    -e HF_HUB_OFFLINE=0 \
    -e TRANSFORMERS_OFFLINE=0 \
    -e EMBEDDING_LOCAL_FILES_ONLY=false \
    backend python -m backend.scripts.index_knowledge

docker compose up -d --wait --wait-timeout 180
```

Open [http://localhost:3002](http://localhost:3002) and upload `data/samples/sales.csv`. Stop with `docker compose stop` to preserve volumes.

For authenticated operation and live Gemini requests, stop the base stack and follow the [Auth0 authentication guide](docs/authentication.md). Configure your own tenant and credentials; never commit secrets.

## Security and scope

Authentication, backend dataset isolation, bounded requests, read-only SQL restrictions and sanitized request logging are implemented. Dataset access was tested with two authenticated accounts.

Use synthetic or non-sensitive data: questions, schema, selected results and knowledge excerpts may be sent to an external AI provider with user acknowledgement. This is a locally verified demonstration, not a publicly deployed production service. Public HTTPS hosting, signing-key rotation, physical CUDA testing and independent security review remain future work.

## Documentation

- [Authentication and authenticated Docker deployment](docs/authentication.md)
- [AI evaluation and observability](docs/evaluation.md)
- [System architecture](docs/images/architecture.png)

Developed by **Temitope Komolafe** | [GitHub](https://github.com/komolafetemitope14)
