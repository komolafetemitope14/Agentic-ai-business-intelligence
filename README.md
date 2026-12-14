# Agentic AI Business Intelligence Platform

![Project Status](https://img.shields.io/badge/Status-Under%20Development-orange)
![Python](https://img.shields.io/badge/Python-3.12-blue)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688)
![DuckDB](https://img.shields.io/badge/Database-DuckDB-yellow)
![Pandas](https://img.shields.io/badge/Data-Pandas-150458)
![Tests](https://img.shields.io/badge/Tests-73%20Passing-brightgreen)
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

The current implementation provides a working data ingestion and
deterministic business analytics backend. Natural language processing,
LLM integration, and agentic capabilities are planned for subsequent
development phases.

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

The current backend already supports predefined sales metrics,
regional revenue analysis, and product revenue analysis through
REST API endpoints.

Natural language question processing will be introduced in Phase 3.

## Current System Architecture

The following diagram represents the implemented backend architecture.

```mermaid
flowchart TD
    A[Business User or API Client] --> B[FastAPI Backend]

    B --> C[Dataset API Router]
    B --> D[Analytics API Router]

    C --> E[Dataset Storage Service]
    C --> F[Data Ingestion Service]

    E --> G[Local CSV Storage]
    G --> F

    D --> E
    D --> F
    D --> H[Dataset Validation Service]

    F --> I[Pandas DataFrame]
    I --> H

    H --> J[Analytics Service]
    J --> K[Database Service]
    K --> L[In-Memory DuckDB]

    L --> M[Analytical Results]
    M --> N[JSON API Response]
    N --> A
```

### Architectural Principles

- Separation of API routing and business logic.
- Service-oriented backend organization.
- Dependency injection for testable application components.
- File-backed dataset persistence.
- Independent in-memory analytical database connections.
- Deterministic SQL-based business calculations.
- Dataset validation before analytical execution.
- Temporary storage for automated testing.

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

Structured business data will be queried using analytical databases.

Retrieval-augmented generation will provide organizational context,
including business definitions, documentation, and relevant domain
knowledge.

Numerical business results will be grounded in database query results
rather than generated directly by the language model.

## Technology Stack

### Backend and API

| Technology | Purpose | Status |
|---|---|---|
| Python 3.12 | Core programming language | Implemented |
| FastAPI | REST API development | Implemented |
| Uvicorn | ASGI web server | Implemented |
| Pydantic | API request validation | In use |
| uv | Python environment and dependency management | Implemented |
| python-multipart | Multipart file upload processing | Implemented |
| SQLAlchemy | Database integration | Planned |

### Data Processing and Analytics

| Technology | Purpose | Status |
|---|---|---|
| Pandas | Data processing and transformation | Implemented |
| NumPy | Numerical data validation | Implemented |
| DuckDB | Analytical SQL execution | Implemented |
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

### Backend Foundation

- Python 3.12 development environment.
- Python version management using uv.
- Isolated virtual environment.
- FastAPI backend application.
- Uvicorn development server.
- Root API endpoint.
- Health-check API endpoint.
- Interactive Swagger API documentation.
- Production and development dependency separation.
- Feature-branch Git development workflow.

### Business Data Ingestion

- CSV file uploads through a REST API.
- Application-level file size limit of 5 MiB.
- File extension validation.
- Empty file detection.
- Malformed CSV error handling.
- Pandas-based dataset loading.
- Dataset metadata extraction.
- Column name and data type discovery.
- Missing value detection.
- Unique dataset identification using UUIDs.
- Local file-backed dataset storage.
- Dataset retrieval using unique identifiers.
- Paginated dataset previews.
- JSON-compatible representation of missing values.

### Analytical Database

- DuckDB integration.
- DataFrame-to-table conversion.
- Analytical table creation.
- Database table discovery.
- Database schema extraction.
- Trusted internal SQL query execution.
- Independent in-memory database connections.
- Database connection lifecycle management.

### Dataset Validation

- Required column validation.
- Missing required value detection.
- Numeric data type conversion.
- Invalid numerical value rejection.
- Non-finite numerical value rejection.
- Analysis-specific schema requirements.
- Preservation of the original DataFrame during validation.

### Business Analytics

The platform currently calculates:

- Total revenue.
- Total profit.
- Total distinct orders.
- Total units sold.
- Average order value.
- Profit margin.
- Revenue by region.
- Revenue by product.

### Testing and Reliability

- Unit testing of individual services.
- API integration testing.
- Complete API workflow testing.
- Invalid upload recovery testing.
- Sequential dataset isolation testing.
- Dataset persistence across client instances.
- Business metric reconciliation.
- OpenAPI contract verification.
- Dependency compatibility verification.

The current implementation has 73 verified passing automated tests.

AI integration and the customer-facing frontend have not yet been
implemented.

## Project Structure

```text
Agentic-ai-business-intelligence/
├── backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routes/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── analytics.py
│   │   │   │   └── datasets.py
│   │   │   └── __init__.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── analytics.py
│   │   │   ├── database.py
│   │   │   ├── ingestion.py
│   │   │   ├── storage.py
│   │   │   └── validation.py
│   │   ├── __init__.py
│   │   └── main.py
│   ├── tests/
│   │   ├── test_analytics.py
│   │   ├── test_analytics_api.py
│   │   ├── test_database.py
│   │   ├── test_dataset_retrieval.py
│   │   ├── test_datasets.py
│   │   ├── test_end_to_end.py
│   │   ├── test_ingestion.py
│   │   ├── test_main.py
│   │   └── test_validation.py
│   ├── __init__.py
│   ├── requirements.txt
│   └── requirements-dev.txt
├── data/
│   ├── samples/
│   │   └── sales.csv
│   └── uploads/
├── .gitignore
├── .python-version
├── LICENSE
└── README.md
```

The `data/uploads/` directory is created when needed and is excluded
from Git. Uploaded customer datasets are not intended to be committed
to the repository.

### Service Responsibilities

| Component | Responsibility |
|---|---|
| main.py | FastAPI application initialization and router registration |
| routes/datasets.py | Dataset upload, metadata, and preview endpoints |
| routes/analytics.py | Business analytics endpoints and service orchestration |
| services/ingestion.py | CSV loading and dataset metadata extraction |
| services/storage.py | Dataset storage and UUID-based file retrieval |
| services/database.py | DuckDB connections and SQL execution |
| services/analytics.py | Business metric calculations |
| services/validation.py | Analytical dataset validation |

## Getting Started

### Prerequisites

- Linux, macOS, or a compatible development environment.
- Git.
- Python 3.12.
- uv package manager.
- curl for manual API testing.

### 1. Clone the Repository

```bash
git clone https://github.com/komolafetemitope14/Agentic-ai-business-intelligence.git

cd Agentic-ai-business-intelligence
```

To access the active integration branch after Phase 2 is merged:

```bash
git checkout develop
```

The main branch is reserved for stable application releases.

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

Verify dependency compatibility:

```bash
uv pip check
```

### 6. Start the Backend Server

From the root directory of the project:

```bash
python -m uvicorn backend.app.main:app --reload
```

The application will be available at:

http://127.0.0.1:8000

Keep the server running and open another terminal for API testing.

Activate the virtual environment in the second terminal before using
Python commands.

## API Endpoints

### Application Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Application welcome message and version |
| GET | `/health` | Application health status |

### Dataset Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/datasets/upload` | Upload and validate a CSV dataset |
| GET | `/api/v1/datasets/{dataset_id}` | Retrieve dataset metadata |
| GET | `/api/v1/datasets/{dataset_id}/preview` | Retrieve paginated dataset records |

### Business Analytics Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/datasets/{dataset_id}/metrics` | Retrieve business performance indicators |
| GET | `/api/v1/datasets/{dataset_id}/revenue-by-region` | Retrieve regional revenue |
| GET | `/api/v1/datasets/{dataset_id}/revenue-by-product` | Retrieve product revenue |

### API Documentation

| Method | Endpoint | Description |
|---|---|---|
| GET | `/docs` | Interactive Swagger API documentation |
| GET | `/redoc` | Alternative API documentation |
| GET | `/openapi.json` | OpenAPI specification |

The application currently exposes eight application API paths,
excluding the built-in documentation routes.

## API Usage Examples

### 1. Root Endpoint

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

### 2. Health Check

```bash
curl http://127.0.0.1:8000/health
```

Expected response:

```json
{
    "status": "healthy"
}
```

### 3. Upload a Dataset

A synthetic sales dataset is included in the repository.

```bash
curl -X POST \
    -F "file=@data/samples/sales.csv" \
    http://127.0.0.1:8000/api/v1/datasets/upload
```

A successful upload returns HTTP 201 Created.

The response includes:

- A success message.
- A unique dataset identifier.
- The original filename.
- File size in bytes.
- Dataset row count.
- Dataset column count.
- Column names.
- Inferred data types.
- Missing value counts.

The included sample dataset contains 20 records and 10 columns.

### 4. Configure API Variables

Copy the dataset identifier returned by the upload endpoint.

```bash
BASE_URL="http://127.0.0.1:8000/api/v1/datasets"

DATASET_ID="replace-with-your-dataset-id"
```

Use the actual UUID returned by your upload request.

### 5. Retrieve Dataset Metadata

```bash
curl -s "$BASE_URL/$DATASET_ID" \
    | python -m json.tool
```

This endpoint returns the dataset identifier and dataset summary.

### 6. Preview Dataset Records

```bash
curl -s "$BASE_URL/$DATASET_ID/preview?limit=5&offset=0" \
    | python -m json.tool
```

Retrieve the next five records:

```bash
curl -s "$BASE_URL/$DATASET_ID/preview?limit=5&offset=5" \
    | python -m json.tool
```

Supported pagination parameters:

| Parameter | Default | Constraints |
|---|---|---|
| limit | 10 | Minimum 1, maximum 100 |
| offset | 0 | Minimum 0 |

The response includes the total row count, pagination information,
column names, and the requested records.

### 7. Retrieve Business Metrics

```bash
curl -s "$BASE_URL/$DATASET_ID/metrics" \
    | python -m json.tool
```

Expected response for the included sample dataset:

```json
{
    "dataset_id": "<your-dataset-id>",
    "metrics": {
        "total_revenue": 33820.0,
        "total_profit": 9000.0,
        "total_orders": 20,
        "total_units_sold": 77,
        "average_order_value": 1691.0,
        "profit_margin": 26.61
    }
}
```

### 8. Retrieve Revenue by Region

```bash
curl -s "$BASE_URL/$DATASET_ID/revenue-by-region" \
    | python -m json.tool
```

Expected regional revenue for the sample dataset:

| Region | Total Revenue |
|---|---:|
| Lagos | 14,110 |
| Abuja | 6,430 |
| Kano | 5,300 |
| Ibadan | 4,280 |
| Port Harcourt | 3,700 |
| **Total** | **33,820** |

### 9. Retrieve Revenue by Product

```bash
curl -s "$BASE_URL/$DATASET_ID/revenue-by-product" \
    | python -m json.tool
```

Expected product revenue for the sample dataset:

| Product | Total Revenue |
|---|---:|
| Laptop | 14,400 |
| Smartphone | 7,200 |
| Tablet | 5,400 |
| Monitor | 4,200 |
| Headphones | 1,200 |
| Keyboard | 880 |
| Mouse | 540 |
| **Total** | **33,820** |

### 10. Interactive API Documentation

Swagger UI:

http://127.0.0.1:8000/docs

ReDoc:

http://127.0.0.1:8000/redoc

The Swagger interface allows developers to upload datasets, inspect
request parameters, execute analytical requests, and examine API
responses directly from a browser.

## Sample Business Dataset

The repository includes a synthetic sales dataset at:

```text
data/samples/sales.csv
```

### Dataset Schema

| Column | Description |
|---|---|
| order_id | Order identifier |
| order_date | Date of the order |
| product | Product name |
| category | Product category |
| region | Sales region |
| quantity | Number of units sold |
| unit_price | Selling price per unit |
| revenue | Recorded sales revenue |
| cost | Recorded cost |
| profit | Recorded sales profit |

The dataset contains 20 records and 10 columns.

It is intended for development, demonstration, and automated testing.

The monetary values use unspecified demonstration currency units.

### Verified Business Performance

| Metric | Value |
|---|---:|
| Total revenue | 33,820 |
| Total profit | 9,000 |
| Total orders | 20 |
| Total units sold | 77 |
| Average order value | 1,691 |
| Profit margin | 26.61% |
| Highest revenue region | Lagos |
| Highest revenue product | Laptop |

### Business Metric Definitions

Total revenue:

```text
SUM(revenue)
```

Total profit:

```text
SUM(profit)
```

Total orders:

```text
COUNT(DISTINCT order_id)
```

Total units sold:

```text
SUM(quantity)
```

Average order value:

```text
Total revenue / Total distinct orders
```

Profit margin:

```text
(Total profit / Total revenue) * 100
```

Average order value and profit margin are rounded to two decimal
places.

The current implementation returns zero for average order value
when there are no orders and zero for profit margin when revenue
is zero. These are application conventions for the demonstration,
not universal accounting definitions.

### Analytical Consistency

The following calculations have been verified against the sample
dataset:

```text
Total revenue from business metrics: 33,820

Total revenue grouped by region:     33,820

Total revenue grouped by product:    33,820

Total revenue from preview records:  33,820

Difference:                              0
```

The platform uses deterministic SQL calculations to establish a
reliable baseline for future AI-generated analytical queries.

## Dataset Validation

The platform separates general dataset ingestion from analytical
validation.

A valid CSV dataset can be uploaded and inspected even if it does
not contain the columns required for sales analytics.

### Required Analytical Columns

| Analysis | Required Columns |
|---|---|
| Business metrics | order_id, revenue, profit, quantity |
| Revenue by region | region, revenue |
| Revenue by product | product, revenue |

The validation service checks that:

- Required columns exist.
- Required values are not missing.
- Numerical columns contain convertible numeric values.
- Numerical columns do not contain non-finite values.

An incompatible dataset returns HTTP 422 when an unsupported
analytical operation is requested.

The original dataset remains available for metadata retrieval and
record previews.

## API Error Handling

| HTTP Status | Description |
|---|---|
| 200 OK | Successful retrieval or analytical request |
| 201 Created | Successful dataset upload |
| 400 Bad Request | Empty or invalid CSV dataset |
| 404 Not Found | Requested dataset does not exist |
| 413 Payload Too Large | Uploaded file exceeds the 5 MiB application limit |
| 415 Unsupported Media Type | Unsupported file extension |
| 422 Unprocessable Entity | Invalid request parameters or analytical dataset |
| 500 Internal Server Error | Unexpected storage or analytical processing failure |

### Example: Nonexistent Dataset

```bash
curl -i \
    "$BASE_URL/00000000-0000-4000-8000-000000000000/metrics"
```

Expected response:

```json
{
    "detail": "Dataset not found."
}
```

HTTP status: 404 Not Found.

### Example: Invalid Dataset Identifier

```bash
curl -i "$BASE_URL/invalid-id/metrics"
```

Expected HTTP status: 422 Unprocessable Entity.

## Automated Testing

The project uses Pytest and FastAPI TestClient for automated testing.

Tests cover individual services, API integration, and complete
business analytics workflows.

### Run All Tests

```bash
python -m pytest backend/tests/ -v
```

### Run Individual Test Modules

Application foundation:

```bash
python -m pytest backend/tests/test_main.py -v
```

Data ingestion:

```bash
python -m pytest backend/tests/test_ingestion.py -v
```

Analytical database:

```bash
python -m pytest backend/tests/test_database.py -v
```

Business analytics:

```bash
python -m pytest backend/tests/test_analytics.py -v
```

Dataset uploads:

```bash
python -m pytest backend/tests/test_datasets.py -v
```

Dataset retrieval:

```bash
python -m pytest backend/tests/test_dataset_retrieval.py -v
```

Dataset validation:

```bash
python -m pytest backend/tests/test_validation.py -v
```

Analytics API:

```bash
python -m pytest backend/tests/test_analytics_api.py -v
```

Complete API workflows:

```bash
python -m pytest backend/tests/test_end_to_end.py -v
```

### Current Test Results

| Test Module | Passing Tests |
|---|---:|
| Application foundation | 3 |
| CSV ingestion | 6 |
| DuckDB database | 6 |
| Analytics service | 5 |
| Dataset upload API | 10 |
| Dataset retrieval API | 15 |
| Dataset validation service | 8 |
| Analytics API | 15 |
| End-to-end workflows | 5 |
| **Total** | **73** |

Latest verified test results:

```text
73 passed in 1.93s
```

Verified on December 14, 2026, using Python 3.12.16.

Execution times may vary across development environments.

### End-to-End Workflow Coverage

The workflow tests verify:

- Complete dataset upload and business analytics workflow.
- Dataset metadata consistency.
- Pagination across all sample dataset records.
- Revenue, profit, and quantity reconciliation.
- Recovery after invalid file uploads.
- Graceful handling of incompatible datasets.
- Dataset persistence across client and storage instances.
- Required OpenAPI paths and HTTP methods.

These tests execute complete API workflows in-process using
FastAPI TestClient.

Full browser-based testing, concurrent load testing, and deployed
system testing are planned for subsequent phases.

### Test Isolation

Automated API tests use temporary storage directories through
FastAPI dependency overrides.

This prevents test datasets from being written into the application's
normal upload directory.

Analytical operations use independent in-memory DuckDB connections.

Sequential dataset isolation is tested to verify that analyzing one
dataset does not alter the analytical results of another dataset.

### Dependency Verification

```bash
uv pip check
```

Latest verified result:

```text
Checked 30 packages
All installed packages are compatible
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

### Phase 2: Business Data Ingestion and Analytics

- [x] Install Pandas and DuckDB.
- [x] Implement CSV file upload.
- [x] Validate uploaded datasets.
- [x] Process business data using Pandas.
- [x] Integrate DuckDB.
- [x] Extract dataset schemas.
- [x] Execute trusted analytical SQL queries.
- [x] Implement UUID-based dataset storage.
- [x] Implement dataset metadata retrieval.
- [x] Implement paginated dataset previews.
- [x] Calculate business performance metrics.
- [x] Implement revenue analysis by region.
- [x] Implement revenue analysis by product.
- [x] Implement analytical dataset validation.
- [x] Implement unit and integration tests.
- [x] Implement complete API workflow tests.
- [x] Update project documentation.

### Phase 3: Natural Language to SQL

- [ ] Integrate OpenAI API.
- [ ] Configure secure API key management.
- [ ] Implement natural language question processing.
- [ ] Implement schema-aware prompt construction.
- [ ] Generate SQL queries using an LLM.
- [ ] Implement structured LLM outputs.
- [ ] Validate generated SQL using SQLGlot.
- [ ] Restrict queries to read-only operations.
- [ ] Enforce query execution safeguards.
- [ ] Execute validated queries.
- [ ] Generate business-friendly explanations.
- [ ] Test AI-generated SQL against known analytical results.

### Phase 4: Frontend Development

- [ ] Initialize Next.js application.
- [ ] Build responsive user interface.
- [ ] Implement dataset upload interface.
- [ ] Implement dataset preview interface.
- [ ] Build business performance dashboards.
- [ ] Implement conversational analytics interface.
- [ ] Generate interactive charts.
- [ ] Display analytical results.

### Phase 5: Retrieval-Augmented Generation

- [ ] Implement document ingestion.
- [ ] Generate text embeddings.
- [ ] Integrate vector database.
- [ ] Retrieve relevant business context.
- [ ] Retrieve business definitions and documentation.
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
- [ ] Evaluate analytical result correctness.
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
- [ ] Implement production-grade upload restrictions.
- [ ] Implement application logging and audit trails.
- [ ] Implement concurrent request and load testing.
- [ ] Containerize application using Docker.
- [ ] Configure GitHub Actions.
- [ ] Deploy application to AWS.

## Security Principles

The platform is being developed around the following security
principles:

- Read-only access for AI-generated analytical queries.
- SQL parsing and validation before execution.
- Secure management of API keys and credentials.
- Dataset access controls and user isolation.
- Input validation and file upload restrictions.
- Protection against prompt injection.
- Query execution limits and timeouts.
- Application logging and audit trails.

### Implemented Safeguards

- CSV file extension validation.
- Application-level upload size restriction.
- Empty and malformed CSV rejection.
- UUID-based dataset filenames.
- UUID validation for dataset retrieval.
- Internal database table name validation.
- Analytical schema and numeric value validation.
- Independent analytical database connections.
- Git exclusion of uploaded datasets.
- Git exclusion of local environment and secret files.
- Temporary storage for automated API testing.

### Planned Safeguards

- Authentication and authorization.
- Customer-level dataset ownership enforcement.
- Read-only execution of AI-generated SQL.
- SQL syntax and semantic validation.
- Query resource limits and execution timeouts.
- Prompt injection protection.
- Rate limiting.
- Secure production storage.
- Application monitoring and audit logging.

These controls will be implemented and tested throughout development.

## Current Limitations

The platform is currently a local development prototype.

- CSV is the only supported upload format.
- Excel and external database connections are planned.
- Uploaded datasets are stored on the local filesystem.
- Analytical endpoints currently use predefined sales schemas.
- Natural language question processing is not yet implemented.
- DuckDB analytical tables are created in memory for each request.
- Dataset previews currently load the underlying CSV before pagination.
- Monetary calculations use floating-point values.
- Comprehensive financial validation and exact decimal accounting
  are not yet implemented.
- Authentication and dataset ownership controls are not implemented.
- UUID identifiers do not constitute access authorization.
- The application-level upload limit is not a complete production
  request-size protection mechanism.
- Concurrent request safety and production-scale performance have
  not yet been established.
- AI-generated SQL execution is not yet supported.
- Production deployment and continuous integration are planned.

The current database execution service is intended for trusted
internal SQL only.

The application should not be exposed to untrusted users or used
with sensitive production data in its current state.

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

Each development milestone includes:

- Feature implementation.
- Manual verification.
- Automated testing.
- Regression testing.
- Documentation updates.
- Git review and version control.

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

### Forward Deployed Engineering

The project also serves as a practical engineering initiative focused
on developing skills relevant to Forward Deployed Engineering.

These include:

- Understanding business problems and customer requirements.
- Translating requirements into working technical solutions.
- Integrating data systems and application services.
- Handling inconsistent and incompatible customer datasets.
- Debugging application and integration failures.
- Validating business outcomes against deterministic calculations.
- Building reliable and maintainable AI-enabled applications.
- Evaluating AI performance against measurable business objectives.
- Preparing applications for secure customer deployment.

## Project Status

Under active development.

Completed implementation milestones:

- Phase 1: Project Foundation and Backend.
- Phase 2: Business Data Ingestion and Analytics.

Current development milestone:

- Phase 2 documentation and Git integration.

Next major milestone:

- Phase 3: Natural Language to SQL and LLM Integration.

Current verified engineering results:

| Metric | Value |
|---|---:|
| Passing automated tests | 73 |
| Failed automated tests | 0 |
| Application API paths | 8 |
| Analytical API endpoints | 3 |
| Compatible installed packages | 30 |
| Sample dataset records | 20 |
| Sample dataset columns | 10 |

## Author

Developed by Temitope Komolafe.

GitHub: https://github.com/komolafetemitope14

## License

This project is licensed under the MIT License.

See the LICENSE file for details.
