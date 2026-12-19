# Agentic AI Business Intelligence Platform

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-Frontend-3178C6?logo=typescript&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688?logo=fastapi&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-React-000000?logo=nextdotjs)
![Gemini](https://img.shields.io/badge/Gemini-LLM-4285F4)
![Qdrant](https://img.shields.io/badge/Qdrant-RAG-DC244C)
![LangGraph](https://img.shields.io/badge/LangGraph-Agent_Workflows-146C60)
![MCP](https://img.shields.io/badge/MCP-Tool_Integration-555555)
![Auth0](https://img.shields.io/badge/Auth0-Authentication-EB5424?logo=auth0&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Local_Deployment-2496ED?logo=docker&logoColor=white)
![Tests](https://img.shields.io/badge/Automated_Tests-2567_passed-brightgreen)
![Version](https://img.shields.io/badge/Version-0.1.0-blue)

An end-to-end AI-powered business intelligence platform combining **secure Text-to-SQL, Retrieval-Augmented Generation (RAG), tool-using agents, Model Context Protocol (MCP), business dashboards, evaluation and authenticated local deployment**.

Built by **Temitope Komolafe** to demonstrate how AI engineering, data engineering, software engineering and enterprise integration can work together in a practical analytical application.

## Contents

- [Overview](#overview)
- [Application walkthrough](#application-walkthrough)
- [Architecture](#architecture)
- [End-to-end workflow diagrams](#end-to-end-workflow-diagrams)
- [Technology stack](#technology-stack)
- [AI evaluation and observability](#ai-evaluation-and-observability)
- [Security and responsible AI](#security-and-responsible-ai)
- [Getting started](#getting-started)
- [Testing and continuous integration](#testing-and-continuous-integration)
- [Project structure](#project-structure)
- [Roadmap and limitations](#roadmap-and-limitations)
- [Author](#author)

## Overview

Business users often need to combine numerical data with policies, definitions and business context. This application allows a user to upload a CSV, explore key performance indicators, ask analytical questions in natural language and generate an evidence-linked management report.

Rather than asking a language model to calculate figures directly, the platform uses Gemini to generate analytical SQL or an execution plan. The backend validates proposed operations, DuckDB performs numerical calculations, and the model or reporting service turns results into readable findings.

The application also retrieves relevant excerpts from synthetic policy documents when a question requires business-specific knowledge. Auth0 sign-in, server-side token validation and dataset ownership checks allow separate authenticated users to have isolated analytical workspaces.

The examples below use the included synthetic sales dataset and demonstration knowledge documents. They do not represent real company performance.

### At a glance

![Agentic BI dashboard displaying six business KPIs and revenue visualizations](docs/images/overview-kpis.png)

*Actual running application: the Overview page presents revenue, profit, total orders, profit margin, units sold and average order value.*

The screenshots in this README are captured from the running application, not mockups. The dashboard and agent screenshots are supplemented by documented live verification results for authentication, Text-to-SQL, RAG, MCP and LangSmith.

## Application walkthrough

### 1. Authentication and account isolation

Users sign in through Auth0 before accessing protected pages in authenticated mode. The frontend establishes a server-side session, forwards API access tokens to the backend without exposing them to client code, and maintains user-scoped dataset selection.

The real authentication exercise used two separate test accounts. Login and logout worked for both accounts; the users' dataset access was tested independently. Account identifiers and credentials are intentionally omitted from this documentation.

Dataset ownership is enforced by the backend, not merely by hiding data in the UI. Separate test accounts were used to verify sign-in, sign-out and cross-account dataset access restrictions.

### 2. Dataset ingestion and interactive dashboards

Upload a CSV from the Datasets workspace. The backend validates the input, discovers its schema, manages the dataset and exposes analytical metrics and previews.

The Overview workspace presents business metrics, regional and product revenue breakdowns.

![Actual business dashboard displaying regional revenue and product revenue charts](docs/images/overview-charts.png)

*The interactive charts show Lagos as the leading region and Laptop as the leading product. These values are derived from the uploaded synthetic dataset.*

Verified results for the bundled `data/samples/sales.csv`:

| Metric | Result |
|---|---:|
| Records | 20 |
| Columns | 10 |
| Total revenue | 33,820 |
| Total profit | 9,000 |
| Orders | 20 |
| Units sold | 77 |
| Average order value | 1,691 |
| Profit margin | 26.61% |
| Leading region | Lagos — 14,110 |
| Leading product | Laptop — 14,400 |

No currency is assumed because the dataset does not specify one.

### 3. AI Business Analyst — secure Text-to-SQL

The AI Analyst workspace accepts natural-language business questions. Users can select zero-shot or few-shot prompting and optionally enable RAG.

Example question:

> What is the total revenue?

Generated SQL from the authenticated Docker demonstration:

```sql
SELECT SUM(revenue) AS total_revenue FROM sales;
```

Verified database result: **33,820**.

The verified live result included a business explanation, execution statistics and validated SQL. The numerical result above comes from DuckDB, not a language model estimate.

The backend supplies schema context, validates generated SQL, restricts query execution, and returns structured results, explanations and execution metadata. The model does not directly execute unrestricted database operations.

### 4. Retrieval-Augmented Generation — knowledge-grounded analytics

The knowledge pipeline loads Markdown, text and PDF documents, splits them into token-aware chunks, generates normalized embeddings with Sentence Transformers and stores vectors in Qdrant.

When RAG is enabled, the retrieval layer selects relevant business definitions and policy excerpts using semantic similarity. These excerpts inform SQL generation and analytical explanations. Source identifiers allow users to inspect the supporting context.

Example question:

> Which regions are underperforming according to our business performance policy?

The demonstration policy defines regional underperformance as total revenue below 5,000.

```sql
SELECT region, SUM(revenue) AS total_revenue
FROM sales
GROUP BY region
HAVING SUM(revenue) < 5000
ORDER BY total_revenue ASC, region ASC;
```

| Region | Total revenue |
|---|---:|
| Port Harcourt | 3,700 |
| Ibadan | 4,280 |

In the authenticated demonstration, the explanation resolved citation `[S1]` to the synthetic performance policy. It correctly distinguished the two regions below the threshold, and the generated SQL ordered them by revenue. The retrieved context and numerical result were both available for inspection.

The interface displays retrieved filenames, page and chunk identifiers, similarity scores and citation resolution status. Similarity and citation resolution are useful evidence signals, not independent guarantees that every generated statement is true.

The verified local knowledge index contains **3 documents and 7 vectors** using `sentence-transformers/all-MiniLM-L6-v2`, with 384-dimensional embeddings. CPU execution is verified; the CUDA configuration is available but has not been tested on physical NVIDIA GPU hardware.

### 5. Agent Workspace — LangGraph

The Agent Workspace accepts a higher-level objective, generates a bounded plan, invokes registered analytical tools and produces a management report linked to tool evidence.

![Agent objective configuration showing LangGraph and MCP execution choices, optional capabilities and processing consent](docs/images/agent-objective.png)

*Actual Agent Workspace form: execution mode, optional advanced analysis, business knowledge retrieval and explicit external AI processing consent. Enabling a capability makes it available to the planner; it does not mean every execution uses that capability.*

Example objective:

> Prepare a management report covering overall business performance, regional revenue and product revenue.

The demonstrated plan executed three tools:

1. `get_business_metrics` — calculate overall KPIs.
2. `get_regional_revenue` — inspect regional revenue rankings.
3. `get_product_revenue` — inspect product revenue rankings.

Additional registered capabilities include dataset schema inspection, knowledge retrieval and advanced validated SQL analysis. Advanced AI analysis and RAG are optional capabilities.

![Successful LangGraph workflow and completed management report with executive summary and evidence-linked findings](docs/images/langgraph-report.png)

The live report identified Lagos as the leading region and Laptop as the leading product, alongside total revenue of 33,820 and profit of 9,000. All three selected tools completed successfully. This screenshot is a later successful demonstration, with a total response time of 1.95 seconds.

![Agent report recommendations, evidence-linked step references and explicit analytical limitations](docs/images/agent-recommendations.png)

The report includes recommendations tied to the relevant analytical step. It explicitly avoids assuming currency, reporting period or business targets absent from the data.

![Agent execution plan showing three successful analytical tools and Gemini planning telemetry](docs/images/agent-execution-plan.png)

The execution plan shows the exact tools used, status, timings and expandable evidence. In the pictured run the planning model used 1,328 tokens and recorded a workflow execution time of 107.64 ms. This is a single live measurement, not a latency benchmark.

### 6. Agent Workspace — Model Context Protocol (MCP)

The application can execute analytical tools through a local MCP integration as an alternative to the local LangGraph execution mode.

This separates the analytical tool interface from the agent's planning layer. The same business objective was executed through MCP and returned consistent numerical findings with all three selected tools succeeding.

In the independently verified MCP run, all three tools succeeded and the management report was complete. The result matched the numerical findings of the LangGraph demonstration. The available screenshot of the completed report above is explicitly a LangGraph run; MCP verification is documented here using the actual recorded results rather than a mislabeled screenshot.

The reports link findings and recommendations to the relevant execution steps. Business recommendations should be reviewed in the context of actual targets, reporting periods and operational constraints.

## Architecture

![Agentic AI Business Intelligence system architecture diagram](docs/images/architecture.png)

*High-level system flow: authenticated access, deterministic analytics, agentic execution, document retrieval, generated insights and evaluation.*

The logical diagram below highlights the same major components. It separates the **data and knowledge planes** (datasets, DuckDB, documents and Qdrant) from planning and orchestration. Evaluation is a separate application capability, and LangSmith export is explicitly opt-in.

```mermaid
flowchart TD
    U[Business user] --> UI[Next.js frontend]
    IDP[Auth0] <-->|Authentication and server session| UI
    UI --> P[Authenticated API proxy]
    P --> API[FastAPI: validate request and access]
    API --> D[Dataset management and schema discovery]
    API --> Q[Secure AI Analyst]
    API --> AG[Agent planning with Gemini]
    D --> DB[(Dataset storage / DuckDB)]
    Q --> GR[Optional business knowledge retrieval]
    DOC[Business knowledge documents] --> CH[Document loading and token-aware chunking]
    CH --> EMB[Sentence Transformers: CPU or CUDA]
    EMB --> VS[(Qdrant)]
    VS --> GR
    Q --> L[Gemini SQL generation]
    GR --> L
    L --> V[SQLGlot and schema validation]
    V --> DB
    AG --> LG[LangGraph local execution]
    AG --> MCP[MCP execution]
    LG --> TOOLS[Registered analytical tools]
    MCP --> TOOLS
    TOOLS --> DB
    TOOLS --> GR
    DB --> R[Verified query results and tool evidence]
    R --> OUT[Business explanations and reports]
    GR --> OUT
    EVAL[Versioned synthetic benchmark] --> MET[Local evaluation reports]
    MET --> LS[Optional LangSmith metadata export]
```

### Separation of responsibilities

| Component | Responsibility |
|---|---|
| Next.js | Interactive UI, Auth0 sessions, authenticated API proxy |
| FastAPI | Request validation, access enforcement, orchestration and API contracts |
| Gemini | Natural-language query generation, analytical explanations and agent planning |
| DuckDB | Deterministic numerical calculations and analytical SQL execution |
| Sentence Transformers + Qdrant | Embedding generation, vector storage and relevant context retrieval |
| LangGraph + MCP | Bounded, registered analytical tool execution |
| Evaluation framework | Benchmark replay, retrieval metrics, report evidence checks and performance analysis |
| Docker Compose | Local service networking, persistent volumes and health checks |

Docker exposes the frontend through the host loopback interface. The backend communicates with the frontend over an internal Compose network. Authenticated and unauthenticated demonstration stacks have separate named volumes and cannot occupy the same local port simultaneously.

## End-to-end workflow diagrams

### 1. Authenticated request and dataset ownership

The browser obtains an application session through Auth0. For a protected request, the Next.js server resolves its session and API token, and checks that the backend identity matches the session's subject. FastAPI enforces token validity and dataset ownership independently. Knowing the UUID of another user's uploaded dataset does not grant access.

```mermaid
sequenceDiagram
    actor U as Business user
    participant N as Next.js server
    participant I as Auth0
    participant B as FastAPI
    participant D as Owned dataset
    U->>N: Open protected workspace
    N->>I: Authenticate
    I-->>N: Authorization result
    N-->>U: Establish application session
    U->>N: Request dataset analytics
    N->>N: Resolve session and server-side access token
    N->>B: Verify API identity
    B-->>N: Verified subject or rejection
    N->>B: Authorized dataset request
    B->>B: Validate token and dataset ownership
    alt Valid identity and ownership
        B->>D: Perform allowed analytics
        D-->>B: Structured results
        B-->>N: API response
        N-->>U: Display analytics
    else Access rejected
        B-->>N: Unauthorized or not found
        N-->>U: Safe error response
    end
```

### 2. Dataset ingestion and deterministic analytics

The CSV is the source of numerical truth. Input validation and schema discovery happen before analytical use. Dataset APIs expose metadata, previews and business KPIs; the same underlying analytical services are reused by registered agent tools.

```mermaid
flowchart LR
    FILE[CSV upload] --> CHECK{Valid input?}
    CHECK -->|No| ERROR[Reject invalid file]
    CHECK -->|Yes| STORE[Persist owned dataset]
    STORE --> SCHEMA[Discover table and column types]
    STORE --> ANALYSIS[DuckDB analytical operations]
    SCHEMA --> CONTEXT[Schema context for AI]
    ANALYSIS --> VIEW[KPIs and chart data]
    VIEW --> DASH[Interactive dashboard]
```

### 3. Secure natural-language-to-SQL pipeline

The LLM proposes a query, but the application determines whether the operation is allowed. The validator checks query syntax, permitted operations, available tables and columns. Restricted database execution and limits remain part of the server-side pipeline.

```mermaid
flowchart TD
    QUESTION[Business question] --> PREP[Question validation and schema context]
    PREP --> PROMPT[Zero-shot or few-shot prompt]
    CONTEXT[Optional retrieved knowledge] --> PROMPT
    PROMPT --> GEM[Gemini generates SQL]
    GEM --> PARSE[Parse generated response]
    PARSE --> SAFE{SQL and schema checks passed?}
    SAFE -->|No| REJECT[Return safe rejection or clarification]
    SAFE -->|Yes| EXEC[Restricted DuckDB execution]
    EXEC --> ROWS[Structured database results]
    ROWS --> EXPLAIN[Generate analytical explanation]
    CONTEXT --> EXPLAIN
    ROWS --> RESULT[Results, SQL and execution statistics]
    EXPLAIN --> RESULT
```

For example, revenue totals are computed by SQL aggregation, while business explanations are produced separately. This avoids relying on generated arithmetic and makes the calculation inspectable. SQL validation is one layer of defense, not proof of unrestricted safety.

### 4. Knowledge ingestion and retrieval

Index preparation and query-time retrieval are distinct operations. Indexing transforms the supplied documents into stable, searchable chunks. Retrieval obtains relevant context only when requested; a relevance threshold permits knowledge abstention when suitable context is unavailable.

```mermaid
flowchart TD
    subgraph INDEX[Offline index preparation]
        DOCS[Markdown, text and PDF] --> LOAD[Document extraction]
        LOAD --> CHUNK[Token-aware overlapping chunks]
        CHUNK --> MODEL[Local MiniLM embeddings]
        MODEL --> VECTORS[(Qdrant cosine vector search)]
    end
    subgraph QUERY[Query-time retrieval]
        ASK[Business question] --> EMBED[Encode question using same model]
        EMBED --> SEARCH[Retrieve relevant chunks]
        SEARCH --> RELEVANT{Relevant results available?}
        RELEVANT -->|Yes| SOURCES[Source IDs, excerpts and scores]
        RELEVANT -->|No| ABSTAIN[Knowledge unavailable or no matches]
        SOURCES --> PROMPT[Knowledge-enriched analytical prompt]
        ABSTAIN --> FALLBACK[Appropriate abstention or fallback]
        PROMPT --> CITE[Explanation and citation resolution]
    end
    VECTORS --> SEARCH
```

The policy document provides the 5,000 underperformance criterion. DuckDB calculates each region's actual revenue, and the model explains the verified result using retrieved context. Sources are treated as reference data, not privileged instructions.

### 5. Agentic planning, tool execution and reporting

The agent does not receive unrestricted permission to execute arbitrary commands. A business objective and schema context inform a bounded analytical plan. The plan is checked against a registry of supported tools and execution constraints. The selected execution mode runs the tools; the report builder links findings to successful tool evidence.

```mermaid
flowchart TD
    OBJ[Business objective and permitted capabilities] --> PLAN[Gemini analytical planner]
    PLAN --> VALID{Plan and tool arguments valid?}
    VALID -->|No| STOP[Safe failure or clarification]
    VALID -->|Yes| MODE{Execution mode}
    MODE -->|LangGraph| LOCAL[Local registered tool execution]
    MODE -->|MCP| MCPTOOLS[Tool execution via local MCP integration]
    LOCAL --> REG[Approved analytical tools]
    MCPTOOLS --> REG
    REG --> KV[Schema, metrics, revenue or optional AI and RAG]
    KV --> EVIDENCE[Step status and structured evidence]
    EVIDENCE --> REPORT[Evidence-linked report builder]
    REPORT --> RESULT[Summary, findings, recommendations and limitations]
```

| Execution mode | Role in this project |
|---|---|
| LangGraph | Orchestrates the local execution of the approved analytical plan. |
| MCP | Exposes registered analytics through a standardized tool interface and executes the chosen plan through the local integration. |

Both modes were verified against the same synthetic management-report objective. Tool success does not imply that recommendations are suitable for a real organization without reviewing its business context.

### 6. Docker deployment and storage

The local authenticated demonstration uses Docker Compose to manage the frontend and backend. Only the frontend is mapped to the host loopback port; the backend is reached through Compose's internal network. Separate named volumes preserve datasets, the knowledge index and model cache across container recreation. Authentication settings and optional provider credentials are passed to the containers at runtime.

```mermaid
flowchart TD
    BROWSER[Browser: localhost 3002] --> FRONT
    subgraph COMPOSE[Local authenticated Docker Compose project]
        FRONT[Next.js frontend container - port 3000] -->|Internal network: backend 8000| BACK[FastAPI backend container]
        BACK --> DS[(Datasets volume)]
        BACK --> QD[(Qdrant volume)]
        BACK --> HF[(Embedding model cache volume)]
        PEM[Read-only public signing key bind mount] --> BACK
    end
    FRONT <-->|Authentication| AUTH0[Auth0]
    BACK -->|Opt-in AI calls| GEMINI[Gemini API]
```

The base demo and the authenticated demo share the same host port but use separate Compose project names and persistent volumes. Start only one stack at a time. Index the knowledge base while the corresponding backend service is stopped.

### 7. Development, evaluation and release checks

The application is developed on feature branches and tested before merging. GitHub Actions runs the offline backend and frontend quality checks and verifies the containerized demonstration. Live AI requests and synthetic evaluation export are opt-in local operations separate from the credit-free CI pipeline.

```mermaid
flowchart TD
    FEATURE[Feature branch] --> PR[Pull request to develop]
    PR --> PY[Backend compilation and Pytest]
    PR --> TS[Vitest, TypeScript, ESLint and build]
    PR --> DOCKER[Container builds and integration checks]
    PY --> CHECK{Required checks pass?}
    TS --> CHECK
    DOCKER --> CHECK
    CHECK -->|No| FIX[Investigate and correct]
    CHECK -->|Yes| DEV[Merge into develop]
    DEV --> RELEASE[Release PR to main]
    RELEASE --> VERIFY[Review release checks]
    VERIFY --> TAG[Tag and publish version]
```

This diagram describes the release process, not a claim that the final merge or release has already occurred.

## Technology stack

| Layer | Technologies |
|---|---|
| Languages | Python, TypeScript, SQL, YAML, Bash |
| Frontend | Next.js, React, TypeScript, Tailwind CSS, shadcn/ui, Plotly.js |
| Backend | FastAPI, Pydantic, Uvicorn |
| AI | Gemini, Google GenAI SDK, prompt engineering |
| Data engineering | Pandas, DuckDB |
| SQL security | SQLGlot, schema validation, restricted execution |
| RAG | LlamaIndex, Qdrant, Sentence Transformers, PyMuPDF, Hugging Face |
| ML acceleration | PyTorch, CPU and CUDA device selection |
| Agentic AI | LangGraph, LangChain Core, Model Context Protocol |
| Evaluation and observability | Versioned benchmarks, local JSON reports, LangSmith metadata export |
| Identity | Auth0, RS256 JWT verification, user-scoped dataset ownership |
| Testing | Pytest, Pytest-cov, Vitest, TypeScript, ESLint |
| Infrastructure | Docker, Docker Compose, GitHub Actions |
| Development | Linux, Git, GitHub, uv, npm |

## AI evaluation and observability

A versioned synthetic benchmark separates SQL correctness, retrieval quality and agent execution reliability. The framework supports deterministic reference replay and opt-in live provider evaluation.

| Evaluation | Observed result |
|---|---|
| SQL reference replay | 8/8 correct execution results |
| Live SQL benchmark smoke test | 1/1 correct result |
| RAG retrieval | 10/10 retrieval cases |
| RAG abstention | 1/1 unrelated-question case |
| RAG Hit@1 and Hit@3 | 100% on the 10 retrieval cases |
| Mean reciprocal rank | 1.0 on the synthetic retrieval benchmark |
| Agent reference replay | 6/6 evaluations, 3 per execution mode |
| Agent evidence validity and report completion | 100% on those replay cases |
| LangSmith | Explicitly authorized metadata export and run inspection verified |

Reference replay measures deterministic application behavior, not general LLM accuracy. The small live SQL test and demonstration queries are not statistical accuracy estimates. Benchmark data and reports are synthetic.

The authorized LangSmith export was inspected in the user's workspace. The recorded run showed a passing reference-replay evaluation, valid evidence, a correct plan, successful tools and a complete report. This metadata-only verification does not imply that live production tracing, online evaluators or model-call recording are enabled.

Individual measurements from the authenticated Docker demonstrations:

| Operation | Total response time | Additional evidence |
|---|---:|---|
| Revenue query, few-shot + RAG | 22.60 s | SQL execution: 1.10 ms |
| RAG policy analysis | 2.79 s | Retrieval preparation: 32.87 ms |
| LangGraph management report | 5.58 s | Workflow: 124.73 ms |
| MCP management report | 1.63 s | Workflow: 218.95 ms |

Test hardware: ThinkPad T480, Intel Core i7-8550U, approximately 14 GiB RAM, CPU embeddings. These are individual runs, not controlled latency benchmarks or evidence that one execution mode is inherently faster. Screenshots may show measurements from a later successful demonstration rather than the specific runs tabulated here.

See [Evaluation documentation](docs/evaluation.md) for benchmark definitions, reproducibility and the distinction between reference replay and live evaluation.

## Security and responsible AI

Implemented controls include:

- Auth0 login and logout in the authenticated configuration.
- JWT signature, issuer, audience, expiration and required access-scope validation.
- Backend-enforced dataset ownership and isolated browser workspace selection.
- Read-only SQL validation, schema checks, bounded execution and result limits.
- Request size controls, rate limiting, trusted hosts and HTTP security headers.
- Sanitized operational logging and request identifiers.
- Explicit consent for external AI processing in the frontend.
- Retrieved knowledge treated as untrusted reference data.
- Server-side credentials, no secrets committed to version control.
- Non-root Docker containers, internal backend networking and persistent named volumes.

Two authenticated accounts were manually tested. Anonymous protected API calls were rejected; account switching and dataset isolation were verified. A successful Auth0 login is not by itself proof of authorization to access a particular dataset.

**Use synthetic or non-sensitive data.** The external AI provider may receive questions, dataset schema, generated SQL, selected results and retrieved knowledge excerpts depending on the selected capability. Do not publish actual credentials, user identifiers, customer data or tokens in screenshots or logs.

This release is a **local authenticated demonstration**, not a public production deployment. See the limitations below and [authentication setup](docs/authentication.md).

## Getting started

### Prerequisites

- Linux or another compatible development environment
- Python 3.12 and uv for native backend development
- Node.js 22 and npm for native frontend development
- Docker and Docker Compose for containerized execution
- Internet access for dependency and initial embedding model downloads
- Auth0 tenant and regular web application for authenticated mode
- Gemini API key only for live AI requests

Clone the repository:

```bash
git clone https://github.com/komolafetemitope14/Agentic-ai-business-intelligence.git
cd Agentic-ai-business-intelligence
```

### Option A — Local Docker demonstration without authentication

Build the services:

```bash
docker compose build
```

Before starting the backend, initialize the knowledge index. The first run downloads the embedding model into the model-cache volume.

```bash
docker compose run --rm --no-deps \
    -e HF_HUB_OFFLINE=0 \
    -e TRANSFORMERS_OFFLINE=0 \
    -e EMBEDDING_LOCAL_FILES_ONLY=false \
    backend python -m backend.scripts.index_knowledge
```

Start and check the services:

```bash
docker compose up -d --wait --wait-timeout 180
docker compose ps

curl -fsS http://localhost:3002/api/backend/health
```

Open [http://localhost:3002](http://localhost:3002) and upload `data/samples/sales.csv`.

The base Compose configuration intentionally disables authentication and live paid AI calls. Use only the included demonstration data. To stop while retaining volumes:

```bash
docker compose stop
```

### Option B — Authenticated Docker demonstration

Follow the complete [Auth0 authentication guide](docs/authentication.md) to configure your own tenant, API permission, test users, public signing key and ignored environment files.

The authenticated start script uses `compose.yaml` and `compose.auth.yaml` with a separate project name. Credentials are provided at runtime rather than built into the images.

```bash
./scripts/auth-compose.sh config --quiet
./scripts/auth-compose.sh build

./scripts/auth-compose.sh run --rm --no-deps \
    -e HF_HUB_OFFLINE=0 \
    -e TRANSFORMERS_OFFLINE=0 \
    -e EMBEDDING_LOCAL_FILES_ONLY=false \
    backend python -m backend.scripts.index_knowledge

./scripts/auth-compose.sh up -d --wait --wait-timeout 180
./scripts/auth-compose.sh ps
```

Stop the base demonstration before starting this stack because both use host port 3002. Index only when the corresponding backend is stopped, to avoid competing access to local Qdrant storage.

Visit [http://localhost:3002](http://localhost:3002), sign in and upload the synthetic dataset. The guide explains how to opt in to live Gemini calls securely for a local demonstration and disable them again afterwards.

### Option C — Native development

From the repository root:

```bash
uv venv --python 3.12
source .venv/bin/activate

uv pip install -r backend/requirements-cpu.txt
uv pip install -r backend/requirements-dev.txt

cp .env.example .env
```

Copy the environment template only if a local configuration does not already exist. Configure the desired AI provider credentials privately in the local environment.

Prepare the knowledge index and start FastAPI from the repository root:

```bash
EMBEDDING_LOCAL_FILES_ONLY=false \
    python -m backend.scripts.index_knowledge

python -m uvicorn backend.app.main:app \
    --reload --host 127.0.0.1 --port 8000
```

In a separate terminal:

```bash
cd frontend
npm ci

npm run dev -- --hostname 127.0.0.1 --port 3001
```

Open [http://127.0.0.1:3001](http://127.0.0.1:3001). The default native development mode is unauthenticated. For Auth0 use the matching frontend and backend settings in the authentication guide.

## Testing and continuous integration

Final local release regression (19 December 2026):

| Verification | Result |
|---|---|
| Backend automated tests | 2,523 passed |
| Frontend automated tests | 44 passed |
| Total automated tests | 2,567 passed |
| Backend compilation and dependency compatibility | Passed |
| TypeScript | Passed |
| ESLint | 0 errors, 1 logout-navigation warning |
| Next.js optimized production build | Passed |
| Authenticated Docker | Both services healthy |
| Live Gemini, RAG, LangGraph and MCP | Verified with synthetic data |

The logout navigation warning does not block compilation or the verified logout flow. The final CI run must be checked after the authentication changes are pushed; earlier backend, frontend and container CI jobs completed successfully.

Run the backend regression with external AI calls and tracing disabled:

```bash
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 \
GEMINI_API_KEY="" OPENAI_API_KEY="" \
LANGSMITH_TRACING=false LANGCHAIN_TRACING_V2=false \
AUTH_MODE=disabled API_PROTECTION_RATE_LIMIT_ENABLED=false \
python -m pytest backend/tests/ -q

uv pip check
```

Run frontend quality checks:

```bash
cd frontend
BI_AUTH_MODE=disabled npm test
npm run typecheck
npm run lint
BI_AUTH_MODE=disabled NEXT_TELEMETRY_DISABLED=1 npm run build
```

GitHub Actions runs backend and frontend quality checks, builds containers and tests the containerized demonstration using synthetic data without paid provider calls.

## Project structure

```text
Agentic-ai-business-intelligence/
├── .github/workflows/       # Continuous integration
├── backend/
│   ├── app/
│   │   ├── api/             # FastAPI routes
│   │   ├── core/            # Configuration and request security
│   │   ├── prompts/         # SQL, explanation and agent planning prompts
│   │   ├── schemas/         # Validated request and response contracts
│   │   └── services/        # Analytics, SQL, RAG, agent and MCP services
│   ├── evaluation/          # Benchmark evaluators and observability
│   ├── scripts/             # Indexing, evaluations and MCP server
│   ├── tests/               # Backend regression tests
│   ├── Dockerfile
│   └── requirements*.txt    # Shared, agentic, CPU, CUDA and dev profiles
├── frontend/
│   ├── src/
│   │   ├── app/             # Pages and server-side API routes
│   │   ├── components/      # UI and analytical visualizations
│   │   ├── context/         # Session and dataset-scoped state
│   │   ├── lib/             # API client and Auth0 integration
│   │   └── types/           # TypeScript contracts
│   ├── tests/
│   ├── Dockerfile
│   └── package.json
├── data/
│   ├── samples/             # Synthetic CSV and knowledge documents
│   └── evaluation/          # Versioned benchmark
├── docs/
│   ├── images/              # Architecture and genuine demonstration screenshots
│   ├── authentication.md
│   └── evaluation.md
├── scripts/auth-compose.sh
├── compose.yaml
├── compose.auth.yaml
├── .env.example
├── LICENSE
└── README.md
```

Uploaded datasets, embedding model caches, local database storage, generated evaluation outputs and credential files must remain outside version control.

## Roadmap and limitations

| Phase | Milestone | Status |
|---|---|---|
| 1 | Foundation and backend setup | Implemented |
| 2 | Data ingestion and analytics | Implemented |
| 3 | Secure AI Text-to-SQL | Implemented |
| 4 | Interactive frontend | Implemented |
| 5 | Retrieval-Augmented Generation | Implemented |
| 6 | LangGraph and MCP workflows | Implemented |
| 7 | Evaluation and observability | Implemented |
| 8 | Security, authentication and local container deployment | Implemented; release checks pending |

Version 0.1.0 is scoped to an authenticated local demonstration. Future development includes:

- Physical NVIDIA GPU validation and comparative CPU/CUDA benchmarks.
- Broader real-world, adversarial and multi-dataset evaluation.
- Production identity lifecycle, email verification and role management.
- Public HTTPS deployment, automated signing-key rotation, distributed rate limiting, durable storage, monitoring and operational recovery.
- Scalability, load testing and independent security review.

## Author

**Temitope Komolafe**

AI Engineering · Agentic Systems · Data Engineering · Enterprise AI Integration · Forward Deployed Engineering

[GitHub profile](https://github.com/komolafetemitope14)

See the repository [LICENSE](LICENSE) for licensing terms.
