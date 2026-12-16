# Platform backend (FastAPI + Genesis Engine).
# Build from the repository root so the engine package is included:
#   docker build -f backend/Dockerfile -t genesisweb-backend .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# gcc and libpq for asyncpg; Node.js so build verification can check generated frontends
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libpq-dev \
    nodejs \
    npm \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

# The API imports genesis_engine from the repository root, so keep the same layout
COPY genesis_engine/ genesis_engine/
COPY backend/ backend/
RUN mkdir -p workspace

WORKDIR /app/backend
EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
