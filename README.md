# Agentic AI Business Intelligence Platform

![Project Status](https://img.shields.io/badge/Status-Under%20Development-orange)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688)
![Tests](https://img.shields.io/badge/Tests-3%20Passing-brightgreen)
![License](https://img.shields.io/badge/License-MIT-yellow)

## Project Overview

The Agentic AI Business Intelligence Platform is an AI-powered analytics
application designed to enable businesses to interact with their data
using natural language.

Instead of requiring users to write complex SQL queries or manually
analyze spreadsheets, the platform aims to allow users to ask business
questions, retrieve accurate insights, generate visualizations, and
receive actionable explanations through an intelligent conversational
interface.

The project combines large language models, agentic workflows,
retrieval-augmented generation, analytical databases, and modern
full-stack engineering practices.

## Business Problem

Organizations generate large volumes of business data across
spreadsheets, databases, and operational systems.

However, accessing meaningful insights often requires:

- Knowledge of SQL and database systems.
- Manual spreadsheet analysis.
- Specialized business intelligence tools.
- Dedicated data analysts.
- Time-consuming reporting processes.

This creates a gap between business decision-makers and the data
required to make informed decisions.

## Proposed Solution

The platform aims to bridge this gap by providing an intelligent
business analytics assistant capable of:

- Accepting structured business datasets.
- Understanding natural language business questions.
- Generating and validating SQL queries.
- Executing analytical queries against business data.
- Generating interactive data visualizations.
- Explaining analytical results in business-friendly language.
- Retrieving relevant business context from organizational documents.
- Performing multi-step analysis using AI agents.

## Example Business Questions

Users will eventually be able to ask questions such as:

- What is our total revenue?
- Which product generated the highest revenue?
- Which region has the strongest sales performance?
- What are our monthly revenue trends?
- Which customers contribute the most revenue?
- How does this month's performance compare to last month?
- Which products are underperforming?
- What business insights can be derived from this dataset?

## Target System Architecture

The following diagram represents the planned architecture.
Not all components have been implemented yet.

```mermaid
flowchart TD
    A[Business User] --> B[Next.js Frontend]
    B --> C[FastAPI Backend]

    C --> D[AI Agent Orchestration]
    D --> E[Large Language Model]
    D --> F[Text-to-SQL Engine]
    D --> G[RAG Pipeline]
    D --> H[MCP Tools]

    F --> I[SQL Validation]
    I --> J[DuckDB / PostgreSQL]

    K[CSV / Excel Files] --> L[Data Ingestion]
    L --> J

    M[Business Documents] --> G
    G --> N[Vector Database]

    J --> O[Analytical Results]
    O --> P[Charts and Explanations]
    P --> B
```

## Technology Stack

### Backend and API

| Technology | Purpose | Status |
|---|---|---|
| Python 3.12 | Core programming language | Implemented |
| FastAPI | REST API development | Implemented |
| Uvicorn | ASGI web server | Implemented |
| Pydantic | Data validation | Installed |
| uv | Python environment and dependency management | Implemented |
| SQLAlchemy | Database integration | Planned |

### Data Processing and Analytics

| Technology | Purpose | Status |
|---|---|---|
| Pandas | Data processing and transformation | Planned |
| DuckDB | Analytical SQL execution | Planned |
| PostgreSQL | Persistent application data | Planned |
| SQLGlot | SQL parsing and validation | Planned |
| Redis | Caching and application state | Planned |

### Artificial Intelligence

| Technology | Purpose | Status |
|---|---|---|
| OpenAI API | Large language model integration | Planned |
| LangGraph | Agentic workflow orchestration | Planned |
| LlamaIndex | Retrieval-augmented generation | Planned |
| Qdrant | Vector database | Planned |
| Sentence Transformers | Text embeddings | Planned |
| Instructor | Structured LLM outputs | Planned |
| FastMCP | Model Context Protocol tools | Planned |

### Frontend

| Technology | Purpose | Status |
|---|---|---|
| Next.js | Web application framework | Planned |
| TypeScript | Type-safe frontend development | Planned |
| Tailwind CSS | User interface styling | Planned |
| shadcn/ui | UI components | Planned |
| Plotly | Interactive data visualizations | Planned |

### Testing, Evaluation and Infrastructure

| Technology | Purpose | Status |
|---|---|---|
| Pytest | Automated testing | Implemented |
| HTTPX2 | API testing client dependency | Implemented |
| DeepEval | LLM evaluation | Planned |
| Ragas | RAG evaluation | Planned |
| Langfuse | AI observability and tracing | Planned |
| Docker | Application containerization | Planned |
| GitHub Actions | Continuous integration and deployment | Planned |
| AWS | Cloud infrastructure and deployment | Planned |

## Current Implementation

The initial backend foundation has been implemented.

Completed capabilities include:

- Python 3.12 development environment.
- Python version management using uv.
- Isolated virtual environment.
- FastAPI backend application.
- Uvicorn development server.
- Root API endpoint.
- Health-check API endpoint.
- Interactive Swagger API documentation.
- Production and development dependency separation.
- Manual API testing using curl.
- Automated API testing using Pytest and TestClient.
- Dependency compatibility verification.
- Feature-branch Git development workflow.

AI integration and business data processing have not yet been
implemented.

## Project Structure

```text
Agentic-ai-business-intelligence/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   └── main.py
│   ├── tests/
│   │   └── test_main.py
│   ├── __init__.py
│   ├── requirements.txt
│   └── requirements-dev.txt
├── .gitignore
├── .python-version
├── LICENSE
└── README.md
```

The project structure will expand as additional components are
implemented.

## Getting Started

### Prerequisites

- Linux, macOS, or a compatible development environment.
- Git.
- Python 3.12.
- uv package manager.

### 1. Clone the Repository

```bash
git clone https://github.com/komolafetemitope14/Agentic-ai-business-intelligence.git

cd Agentic-ai-business-intelligence
```

### 2. Install uv

If uv is not already installed:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Ensure uv is available on your PATH:

```bash
uv --version
```

### 3. Install Python

```bash
uv python install 3.12
```

### 4. Create a Virtual Environment

```bash
uv venv --python 3.12
```

Activate the virtual environment:

```bash
source .venv/bin/activate
```

Verify the Python version:

```bash
python --version
```

### 5. Install Backend Dependencies

For running the application:

```bash
uv pip install -r backend/requirements.txt
```

For development and automated testing:

```bash
uv pip install -r backend/requirements-dev.txt
```

### 6. Start the Backend Server

From the root directory of the project:

```bash
python -m uvicorn backend.app.main:app --reload
```

The application will be available at:

http://127.0.0.1:8000

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Application welcome message and version |
| GET | `/health` | Application health status |
| GET | `/docs` | Interactive Swagger API documentation |
| GET | `/redoc` | Alternative API documentation |
| GET | `/openapi.json` | OpenAPI specification |

### Root Endpoint

```bash
curl http://127.0.0.1:8000/
```

Expected response:

```json
{
  "message": "Welcome to Agentic AI Business Intelligence Platform",
  "version": "0.1.0"
}
```

### Health Check Endpoint

```bash
curl http://127.0.0.1:8000/health
```

Expected response:

```json
{
  "status": "healthy"
}
```

### Interactive API Documentation

Swagger UI:

http://127.0.0.1:8000/docs

ReDoc:

http://127.0.0.1:8000/redoc

## Automated Testing

The project uses Pytest and FastAPI TestClient for automated API
testing.

Run all backend tests:

```bash
python -m pytest backend/tests/ -v
```

### Current Test Results

| Test | Status |
|---|---|
| Root endpoint | PASSED |
| Health endpoint | PASSED |
| Invalid endpoint | PASSED |

Latest verified test results:

```text
3 passed
0 failed
0 warnings
```

Verify dependency compatibility:

```bash
uv pip check
```

## Development Roadmap

### Phase 1: Project Foundation and Backend

- [x] Initialize GitHub repository.
- [x] Establish Git branching strategy.
- [x] Configure Python development environment.
- [x] Implement FastAPI backend.
- [x] Implement health-check endpoint.
- [x] Configure automated testing.
- [x] Verify dependency compatibility.

### Phase 2: Business Data Ingestion

- [ ] Implement CSV file upload.
- [ ] Validate uploaded datasets.
- [ ] Process business data using Pandas.
- [ ] Integrate DuckDB.
- [ ] Extract dataset schemas.
- [ ] Execute analytical SQL queries.
- [ ] Calculate basic business metrics.

### Phase 3: Natural Language to SQL

- [ ] Integrate OpenAI API.
- [ ] Implement natural language question processing.
- [ ] Generate SQL queries using an LLM.
- [ ] Validate generated SQL using SQLGlot.
- [ ] Restrict queries to read-only operations.
- [ ] Execute validated queries.
- [ ] Generate business-friendly explanations.

### Phase 4: Frontend Development

- [ ] Initialize Next.js application.
- [ ] Build responsive user interface.
- [ ] Implement dataset upload interface.
- [ ] Implement conversational analytics interface.
- [ ] Generate interactive charts.
- [ ] Display analytical results.

### Phase 5: Retrieval-Augmented Generation

- [ ] Implement document ingestion.
- [ ] Generate text embeddings.
- [ ] Integrate vector database.
- [ ] Retrieve relevant business context.
- [ ] Ground AI responses in organizational knowledge.

### Phase 6: Agentic AI and MCP

- [ ] Implement LangGraph workflows.
- [ ] Develop analytical AI agents.
- [ ] Implement tool calling.
- [ ] Integrate Model Context Protocol.
- [ ] Support multi-step business analysis.
- [ ] Implement agent execution safeguards.

### Phase 7: Evaluation and Observability

- [ ] Evaluate SQL generation accuracy.
- [ ] Evaluate RAG performance.
- [ ] Evaluate AI-generated explanations.
- [ ] Implement tracing and observability.
- [ ] Monitor latency and token consumption.
- [ ] Establish regression evaluation datasets.

### Phase 8: Security and Deployment

- [ ] Implement authentication and authorization.
- [ ] Protect sensitive business data.
- [ ] Implement prompt injection safeguards.
- [ ] Enforce SQL execution restrictions.
- [ ] Implement query limits and timeouts.
- [ ] Containerize application using Docker.
- [ ] Configure GitHub Actions.
- [ ] Deploy application to AWS.

## Security Principles

The platform will be designed around the following security principles:

- Read-only access for AI-generated analytical queries.
- SQL parsing and validation before execution.
- Secure management of API keys and credentials.
- Dataset access controls and user isolation.
- Input validation and file upload restrictions.
- Protection against prompt injection.
- Query execution limits and timeouts.
- Application logging and audit trails.

These controls will be implemented and tested throughout development.

## Git Branching Strategy

The project follows a feature-branch development workflow.

| Branch | Purpose |
|---|---|
| main | Stable application releases |
| develop | Integration and active development |
| feature/* | New feature implementation |
| fix/* | Bug fixes |
| docs/* | Documentation updates |

New features are developed in isolated branches and integrated into
the development branch through pull requests.

## Engineering Objectives

This project provides practical experience in designing, implementing,
evaluating, and deploying production-oriented AI applications.

Key engineering objectives include:

- Full-stack AI application development.
- Large language model integration.
- Agentic AI system design.
- Retrieval-augmented generation.
- Business data engineering.
- Natural language to SQL systems.
- API development and integration.
- Automated testing and AI evaluation.
- Security and responsible AI implementation.
- Cloud deployment and infrastructure.
- Translating business requirements into technical solutions.

## Project Status

Under active development.

Current milestone: Phase 1 - Project Foundation and Backend.

Next milestone: Phase 2 - Business Data Ingestion with Pandas and DuckDB.

## Author

Developed by Temitope Komolafe.

GitHub: https://github.com/komolafetemitope14

## License

This project is licensed under the MIT License.

See the LICENSE file for details.

