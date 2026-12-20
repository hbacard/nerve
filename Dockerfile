# Backend image: FastAPI + Pydantic AI, dependencies installed with uv from uv.lock.
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /uvx /bin/

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYDANTIC_AI_NO_BANNER=1 \
    PYDANTIC_AI_NO_VERSION_CHECK=1

# Dependencies first: this layer is cached until pyproject.toml or uv.lock change.
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY nerve ./nerve
COPY examples ./examples

# Run as an unprivileged user, who owns the folder where conversations are saved.
RUN useradd --create-home --uid 1001 nerve \
    && mkdir -p /app/data \
    && chown nerve:nerve /app/data \
    && chmod 700 /app/data
USER nerve
ENV NERVE_DB_PATH=/app/data/nerve.db

ENV PATH="/app/.venv/bin:$PATH"
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uvicorn", "nerve.app:app", "--host", "0.0.0.0", "--port", "8000"]
