# UI image: Streamlit + httpx only (no torch, no models). Build context: repository root.
FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.2 /uv /uvx /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml uv.lock ./
# Only the "ui" dependency group, at the exact versions in uv.lock.
RUN --mount=type=cache,target=/root/.cache/uv uv sync --frozen --only-group ui --no-install-project
COPY ui/app.py ui/render.py ./
RUN useradd --create-home app
USER app
EXPOSE 8501
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=8501", \
     "--server.headless=true", "--browser.gatherUsageStats=false"]
