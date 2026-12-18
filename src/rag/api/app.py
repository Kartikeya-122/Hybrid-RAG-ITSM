"""FastAPI app: routes, start-up, auth on ingest, and error mapping.

Every route is `async def`, but the pipeline is synchronous and slow (~30 s per
question with local models). Calling it directly inside an async route would block
the event loop, so /healthz and /docs would hang until the answer finished. Instead
each heavy call runs in a worker thread (`anyio.to_thread.run_sync`) while the loop
keeps serving other requests.
"""

from __future__ import annotations

import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import anyio
from fastapi import Depends, FastAPI, Header, HTTPException, Request, status

from rag.api.schemas import (
    AskRequest,
    AskResponse,
    DocumentsResponse,
    HealthResponse,
    IngestRequest,
    IngestResponse,
)
from rag.api.service import IndexNotReady, RagService, Service
from rag.config import get_settings

NOT_READY = "Index not built yet. Run `python scripts/seed.py` or POST /v1/ingest."


def get_service(request: Request) -> Service:
    """Dependency: the one service built at start-up (or the fake a test injected)."""
    return request.app.state.service


SvcDep = Annotated[Service, Depends(get_service)]


def create_app(service: Service | None = None) -> FastAPI:
    """App factory. Tests pass a fake service; production builds the real one."""

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if service is not None:
            app.state.service = service
            yield
            return
        real = RagService(get_settings())
        await anyio.to_thread.run_sync(real.load)  # ~12 s: models + indexes, once
        app.state.service = real
        yield
        real.close()

    app = FastAPI(
        title="Hybrid RAG for ITSM",
        version="1.0.0",
        description=(
            "Cited answers over IT service management docs. Hybrid retrieval (dense + BM25), "
            "cross-encoder reranking, claim verification, and an explicit 'I don't know'."
        ),
        lifespan=lifespan,
    )

    def require_api_key(svc: SvcDep, x_api_key: Annotated[str | None, Header()] = None) -> None:
        expected = svc.settings.api_key
        if expected is None:
            return  # no key configured: local development
        # compare_digest takes the same time whatever the input, so response timing
        # does not reveal how many leading characters were right.
        if x_api_key is None or not secrets.compare_digest(
            x_api_key.encode(), expected.get_secret_value().encode()
        ):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing or invalid X-API-Key")

    @app.post(
        "/v1/ask",
        response_model=AskResponse,
        summary="Answer a question with citations, or refuse",
        responses={503: {"description": "Index not built yet"}},
    )
    async def ask(req: AskRequest, svc: SvcDep) -> AskResponse:
        try:
            return await anyio.to_thread.run_sync(svc.ask, req.question, req.mode)
        except IndexNotReady as e:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, NOT_READY) from e

    @app.post(
        "/v1/ingest",
        response_model=IngestResponse,
        summary="Rebuild the indexes from the corpus",
        dependencies=[Depends(require_api_key)],
        responses={401: {"description": "Missing or invalid X-API-Key (when one is set)"}},
    )
    async def ingest(svc: SvcDep, req: IngestRequest | None = None) -> IngestResponse:
        strategy = req.strategy if req else None
        return await anyio.to_thread.run_sync(svc.ingest, strategy)

    @app.get(
        "/v1/documents",
        response_model=DocumentsResponse,
        summary="List the indexed documents",
        responses={503: {"description": "Index not built yet"}},
    )
    async def documents(svc: SvcDep) -> DocumentsResponse:
        try:
            return await anyio.to_thread.run_sync(svc.documents)
        except IndexNotReady as e:
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, NOT_READY) from e

    @app.get("/healthz", response_model=HealthResponse, summary="Liveness and readiness")
    async def healthz(svc: SvcDep) -> HealthResponse:
        return await anyio.to_thread.run_sync(svc.health)

    return app
