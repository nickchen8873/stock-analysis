FROM python:3.13-slim AS base

WORKDIR /app

# psycopg needs libpq at runtime; build wheels are bundled with psycopg[binary]
RUN apt-get update && apt-get install -y --no-install-recommends \
        libpq5 \
    && rm -rf /var/lib/apt/lists/*

# --- Heavy deps in their own layer (cached across most code changes) ---
RUN pip install --no-cache-dir \
        "pandas>=2.2,<3" \
        "numpy>=2.0,<3" \
        "psycopg[binary]>=3.2,<4"

# --- Project install (lighter deps + source) ---
COPY pyproject.toml ./
COPY app/ app/
COPY alembic/ alembic/
COPY alembic.ini ./
COPY scripts/ scripts/
RUN pip install --no-cache-dir .

ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
