"""Run the API: uv run python -m rag.api  (then open http://localhost:8000/docs)."""

from __future__ import annotations

import os

import uvicorn

from rag.api.app import create_app
from rag.config import get_settings
from rag.logging_setup import configure_logging


def main() -> None:
    configure_logging(get_settings().log_level)
    # One worker process: the pipeline holds ~1 GB of models in memory, and the GPU
    # serves one local model call at a time, so more processes would not be faster.
    uvicorn.run(
        create_app(),
        host=os.environ.get("API_HOST", "127.0.0.1"),
        port=int(os.environ.get("API_PORT", "8000")),
    )


if __name__ == "__main__":
    main()
