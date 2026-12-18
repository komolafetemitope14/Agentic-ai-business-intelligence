from fastapi import FastAPI

from backend.app.api.routes.datasets import (
    router as datasets_router,
)

from backend.app.api.routes.analytics import (
    router as analytics_router,
)

from backend.app.api.routes.query import (
    router as query_router,
)

from backend.app.api.routes.agent import (
    router as agent_router,
)


app = FastAPI(
    title="Agentic AI Business Intelligence Platform",
    description=(
        "AI-powered business analytics and intelligence API"
    ),
    version="0.1.0",
)


app.include_router(datasets_router)
app.include_router(analytics_router)
app.include_router(query_router)
app.include_router(agent_router)


@app.get("/")
def root():
    return {
        "message": (
            "Welcome to Agentic AI "
            "Business Intelligence Platform"
        ),
        "version": "0.1.0",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
    }
