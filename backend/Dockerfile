FROM python:3.12-slim-bookworm

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/app/model-cache \
    HF_HUB_DISABLE_TELEMETRY=1 \
    TOKENIZERS_PARALLELISM=false \
    OMP_NUM_THREADS=2 \
    MKL_NUM_THREADS=2

WORKDIR /app

# Install required operating system libraries.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        ca-certificates \
        libgomp1 \
    && rm -rf /var/lib/apt/lists/*

# Install the existing Python package manager.
RUN python -m pip install --no-cache-dir uv==0.13.14

# Copy dependency declarations before application source
# to improve Docker layer caching.
COPY backend/requirements*.txt ./backend/

# Install the CPU-specific PyTorch profile first.
RUN uv pip install --system --no-cache \
    -r backend/requirements-cpu.txt

# Install shared RAG and agentic application dependencies.
RUN uv pip install --system --no-cache \
    -r backend/requirements-agentic.txt \
    && uv pip check --system

# Confirm that a CUDA build was not installed accidentally.
RUN python -c "import torch; assert torch.version.cuda is None; print('CPU PyTorch:', torch.__version__)"

# Create an unprivileged application user.
RUN groupadd --gid 10001 app \
    && useradd \
        --uid 10001 \
        --gid 10001 \
        --create-home \
        --shell /usr/sbin/nologin \
        app

# Copy application source and demonstration data.
COPY backend/app/ ./backend/app/

COPY backend/scripts/__init__.py \
     backend/scripts/index_knowledge.py \
     backend/scripts/run_mcp_server.py \
     ./backend/scripts/

COPY data/samples/ ./data/samples/

# Create persistent storage mount points.
RUN mkdir -p \
        /app/data/uploads \
        /app/data/processed/qdrant \
        /app/model-cache \
    && chown -R app:app \
        /app/data/uploads \
        /app/data/processed \
        /app/model-cache

USER app

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "backend.app.main:app", \
     "--host", "0.0.0.0", \
     "--port", "8000", \
     "--workers", "1", \
     "--no-access-log", \
     "--no-server-header", \
     "--no-proxy-headers"]
