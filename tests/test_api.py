"""HTTP layer tests: real FastAPI app and routing, fake pipeline behind it."""

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from rag.api.app import create_app
from rag.api.schemas import (
    AskResponse,
    DocumentOut,
    DocumentsResponse,
    HealthResponse,
    IngestResponse,
)
from rag.api.service import IndexNotReady
from rag.generation.models import Answer, Claim, Confidence, Source
from rag.ingestion.models import Chunk


def sample_answer(mode="hybrid") -> Answer:
    chunk = Chunk(id="ab", text="The eCAB approves within 30 minutes.", source="chg.md", title="T")
    other = Chunk(id="cd", text="Unrelated.", source="x.md", title="X")
    return Answer(
        question="q",
        status="answered",
        text="The eCAB approves within 30 minutes [1].",
        sources=[
            Source(number=1, chunk=chunk, rerank_score=6.123456),
            Source(number=2, chunk=other, rerank_score=-2.0),
        ],
        claims=[
            Claim(
                index=1,
                sentence="The eCAB approves within 30 minutes [1].",
                text="The eCAB approves within 30 minutes.",
                citations=[1],
                verdict="supported",
            )
        ],
        confidence=Confidence(score=0.99, label="high", retrieval=1.0, support=1.0, coverage=1.0),
        model="qwen2.5:7b",
        llm_calls=2,
        retrieval_mode=mode,
    )


class FakeService:
    def __init__(self, settings, ready=True):
        self.settings, self.ready, self.calls = settings, ready, []

    def ask(self, question, mode):
        self.calls.append(("ask", question, mode))
        if not self.ready:
            raise IndexNotReady("no index")
        return AskResponse.from_answer(sample_answer(mode or "hybrid"), "semantic", 1234)

    def ingest(self, strategy):
        self.calls.append(("ingest", strategy))
        return IngestResponse(
            strategy=strategy or "semantic",
            documents=40,
            chunks_indexed=100,
            duplicates_dropped=[],
            avg_words_per_chunk=50.0,
            chunks_hash="abc",
            seconds=1.0,
        )

    def documents(self):
        if not self.ready:
            raise IndexNotReady("no index")
        return DocumentsResponse(
            chunk_strategy="semantic",
            total=1,
            documents=[DocumentOut(source="chg.md", title="T", doc_type="md", chunks=3)],
        )

    def health(self):
        return HealthResponse(
            status="ok",
            index_loaded=self.ready,
            chunks=100,
            llm_reachable=True,
            chunk_strategy="semantic",
            models={},
        )


@pytest.fixture
def fake(settings):
    return FakeService(settings)


@pytest.fixture
def client(fake):
    with TestClient(create_app(fake)) as c:
        yield c


def test_ask_returns_answer_with_cited_sources(client, fake):
    r = client.post("/v1/ask", json={"question": "  Who approves an emergency change?  "})
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "answered" and body["latency_ms"] == 1234
    assert [s["cited"] for s in body["sources"]] == [True, False]
    assert body["sources"][0]["rerank_score"] == 6.123  # rounded for display
    assert body["confidence"]["label"] == "high"
    assert fake.calls == [("ask", "Who approves an emergency change?", None)]  # stripped


def test_ask_passes_the_mode_toggle_through(client, fake):
    r = client.post("/v1/ask", json={"question": "HTTP 429?", "mode": "dense"})
    assert r.status_code == 200 and r.json()["retrieval_mode"] == "dense"
    assert fake.calls[-1] == ("ask", "HTTP 429?", "dense")


@pytest.mark.parametrize(
    "body",
    [
        {},  # missing question
        {"question": "  "},  # blank after stripping
        {"question": "x" * 1001},  # too long
        {"question": "valid question", "mode": "fuzzy"},  # unknown mode
        {"question": "valid question", "quesiton": "typo"},  # unknown field
    ],
)
def test_ask_rejects_invalid_requests_with_422(client, fake, body):
    assert client.post("/v1/ask", json=body).status_code == 422
    assert fake.calls == []  # never reached the pipeline


def test_missing_index_is_503_not_500(settings):
    with TestClient(create_app(FakeService(settings, ready=False))) as c:
        assert c.post("/v1/ask", json={"question": "anything?"}).status_code == 503
        assert c.get("/v1/documents").status_code == 503
        assert c.get("/healthz").json()["index_loaded"] is False


def test_documents_lists_indexed_files(client):
    body = client.get("/v1/documents").json()
    assert body["total"] == 1 and body["documents"][0]["doc_type"] == "md"


def test_ingest_is_open_without_a_configured_key(client, fake):
    r = client.post("/v1/ingest", json={"strategy": "fixed"})
    assert r.status_code == 200 and fake.calls[-1] == ("ingest", "fixed")
    assert client.post("/v1/ingest").status_code == 200  # body is optional


def test_ingest_requires_the_key_when_one_is_set(settings):
    fake = FakeService(settings.model_copy(update={"api_key": SecretStr("s3cret")}))
    with TestClient(create_app(fake)) as c:
        assert c.post("/v1/ingest").status_code == 401
        assert c.post("/v1/ingest", headers={"X-API-Key": "wrong"}).status_code == 401
        assert c.post("/v1/ingest", headers={"X-API-Key": "s3cret"}).status_code == 200
        # asking questions stays open
        assert c.post("/v1/ask", json={"question": "who approves?"}).status_code == 200


def test_openapi_documents_every_route(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert {"/v1/ask", "/v1/ingest", "/v1/documents", "/healthz"} <= set(paths)


# ---------------------------------------------------------------- the real service, no models


def test_service_without_an_index_starts_degraded(settings, tmp_path):
    from rag.api.service import RagService

    svc = RagService(settings.model_copy(update={"index_dir": tmp_path}))
    svc.load()  # must not raise: the API should still start
    with pytest.raises(IndexNotReady):
        svc.ask("anything?")
    with pytest.raises(IndexNotReady):
        svc.documents()
    h = svc.health()  # Ollama points at a closed port in tests
    assert (h.status, h.index_loaded, h.llm_reachable) == ("degraded", False, False)


def test_service_lists_documents_from_the_chunk_file(settings, tmp_path):
    from rag.api.service import RagService
    from rag.ingestion.pipeline import chunks_path, save_chunks

    s = settings.model_copy(update={"index_dir": tmp_path, "chunk_strategy": "semantic"})
    save_chunks(
        [
            Chunk(id="1", text="a", source="incident/b.md", title="B"),
            Chunk(id="2", text="b", source="incident/b.md", title="B"),
            Chunk(id="3", text="c", source="access/a.pdf", title="A"),
        ],
        chunks_path(tmp_path, "semantic"),
    )
    docs = RagService(s).documents()
    assert docs.total == 2
    assert [(d.source, d.doc_type, d.chunks) for d in docs.documents] == [
        ("access/a.pdf", "pdf", 1),
        ("incident/b.md", "md", 2),
    ]
