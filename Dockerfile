# Imagem de produção: as telas (React) e a API (FastAPI) num contêiner só (Render ou VPS). Ver docs/deploy.md.
# Funciona em Intel/AMD e ARM (VM Ampere da Oracle).

# 1) build das telas
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# 2) API + telas prontas
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv
WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY backend/app ./app
COPY backend/alembic.ini ./
COPY --from=web /web/dist ./static
RUN useradd --system --no-create-home radar && chown -R radar /app
USER radar
ENV PATH="/app/.venv/bin:$PATH" STATIC_DIR=/app/static PYTHONUNBUFFERED=1
EXPOSE 8000
# Atrás de um proxy (Render ou Caddy), que informa o IP real e o https. O Render define a porta em PORT.
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
