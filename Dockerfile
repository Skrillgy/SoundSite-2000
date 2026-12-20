FROM python:3.14-slim AS base

ENV PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /uvx /usr/local/bin/

WORKDIR /app

# Dependencies go first so source edits do not invalidate this layer.
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project

COPY alembic.ini ./
COPY alembic ./alembic
COPY app ./app
# Sample catalog and check scripts for "docker compose exec".
COPY scripts ./scripts
COPY tests/data ./tests/data

EXPOSE 8000

# Migrations are idempotent, so they can run on every start.
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]

# Образ для разработки, содержащий тестовые зависимости и тестовые файлы.
FROM base AS development

RUN uv sync --locked --group dev --no-install-project

COPY tests ./tests

# Образ для промышленной эксплуатации по-прежнему остаётся целевым объектом сборки по умолчанию.
FROM base AS production