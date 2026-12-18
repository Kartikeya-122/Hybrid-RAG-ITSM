# API image (also runs the seed job). Build context: the repository root.
FROM python:3.12-slim

# uv pinned to the version that wrote uv.lock, copied from its official image.
COPY --from=ghcr.io/astral-sh/uv:0.11.2 /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    HF_HOME=/opt/models \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 1) Dependencies only, from the lockfile. This layer is cached until uv.lock changes,
#    so editing source code does not reinstall torch. The cache mount keeps uv's download
#    cache on the build machine: it speeds up rebuilds but never enters the image
#    (left in the image it added 1.3 GB).
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev --no-install-project

# 2) Bake the embedding and reranker models into the image: start-up needs no network
#    and every container runs exactly the same model files.
RUN python -c "from sentence_transformers import SentenceTransformer, CrossEncoder; \
SentenceTransformer('BAAI/bge-small-en-v1.5'); \
CrossEncoder('cross-encoder/ms-marco-MiniLM-L-6-v2')"

# 3) The project itself.
COPY src ./src
COPY scripts/seed.py ./scripts/seed.py
COPY data/corpus ./data/corpus
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --no-dev

# Run as an unprivileged user; it owns only the folders the app writes to.
RUN useradd --create-home app && mkdir -p data/index .cache && chown -R app data/index .cache
USER app

ENV API_HOST=0.0.0.0 API_PORT=8000
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=5 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4)"
CMD ["python", "-m", "rag.api"]
