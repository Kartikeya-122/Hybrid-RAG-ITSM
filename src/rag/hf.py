"""Load HuggingFace models from the local cache first, and only go online if missing.

Why: by default sentence-transformers asks the HuggingFace Hub whether a newer
version of each model exists, every time it loads one. On a slow network that
cost ~165 s per start-up here (measured: 181 s to build the pipeline online,
15 s with the check skipped). The models never change for a pinned name, so
after the first download the check buys nothing.
"""

from __future__ import annotations

import logging
from typing import Any

log = logging.getLogger(__name__)


def load_cached[T](factory: type[T], model_name: str, **kwargs: Any) -> T:
    """Build `factory(model_name, **kwargs)` from local files; download only if needed."""
    try:
        return factory(model_name, local_files_only=True, **kwargs)
    except Exception:  # not in the cache yet (the error type varies by library version)
        log.info("%s not in the local cache; downloading it once", model_name)
        return factory(model_name, **kwargs)
