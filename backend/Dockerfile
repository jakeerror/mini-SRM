FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install the package + its dependencies (needs the source present at build).
COPY pyproject.toml ./
COPY app ./app
RUN pip install .

# Remaining project files (alembic config/migrations, etc.).
COPY alembic.ini ./
COPY alembic ./alembic

EXPOSE 8000

# Apply migrations, seed idempotently, then serve.
CMD ["sh", "-c", "alembic upgrade head && python -m app.seed && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
