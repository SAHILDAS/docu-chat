FROM node:24-bookworm-slim AS frontend
WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /usr/local/bin/uv
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev && useradd --create-home docuchat \
    && mkdir /data /model-cache && chown docuchat:docuchat /data /model-cache
COPY backend/ backend/
COPY --from=frontend /frontend/dist /app/web
USER docuchat
ENV DOCUCHAT_DB=/data/docuchat.sqlite3 DOCUCHAT_WEB_ROOT=/app/web HF_HOME=/model-cache OMP_NUM_THREADS=2
EXPOSE 8000
CMD ["/app/.venv/bin/uvicorn", "backend.main:app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
