from fastapi import FastAPI

app = FastAPI(
    title="Agentic AI Business Intelligence Platform",
    description="AI-powered business analytics and intelligence API",
    version="0.1.0"
)


@app.get("/")
def root():
    return {
        "message": "Welcome to Agentic AI Business Intelligence Platform",
        "version": "0.1.0"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }

