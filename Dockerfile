# iCARE full app — FastAPI backend + static frontend.
# Multi-stage: build deps into a venv, ship only the venv + app code.
# No build secrets, no AWS, no credentials baked in. Runs as non-root.
FROM python:3.12-slim AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /build
COPY requirements.txt ./
RUN python -m venv /opt/venv \
    && /opt/venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt

FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    DATABASE_URL="sqlite:////data/icare.db"

# Non-root user; /data holds the SQLite file (named volume in compose).
RUN groupadd --system icare && useradd --system --gid icare --home-dir /app icare \
    && mkdir -p /app /data && chown -R icare:icare /app /data

WORKDIR /app
COPY --from=builder /opt/venv /opt/venv
COPY --chown=icare:icare alembic.ini pyproject.toml ./
COPY --chown=icare:icare backend/ ./backend/
COPY --chown=icare:icare data/ ./data/
COPY --chown=icare:icare frontend/ ./frontend/
COPY --chown=icare:icare scripts/ ./scripts/

USER icare
EXPOSE 8000

# App must answer /health before the orchestrator calls it healthy.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"]

# Migrate, seed (idempotent upsert), then serve.
CMD ["sh", "-c", "alembic upgrade head && python scripts/seed.py --db \"$DATABASE_URL\" && exec uvicorn backend.app.main:app --host 0.0.0.0 --port 8000"]
