import math

import pytest
from rank_bm25 import BM25Okapi

from rag.config import Settings
from rag.indexing.bm25_index import BM25Index
from rag.indexing.embedder import HashEmbedder
from rag.indexing.vector_store import VectorStore
from rag.ingestion.models import Chunk
from rag.retrieval import HybridRetriever
from rag.retrieval.debug import format_trace
from rag.retrieval.fusion import rrf
from rag.retrieval.models import ScoredChunk
from rag.retrieval.reranker import WordOverlapReranker


def mk(name: str, text: str = "") -> Chunk:
    return Chunk(id=name, text=text or name, source=f"{name}.md", title=name)


def ranked(*names: str) -> list[ScoredChunk]:
    return [ScoredChunk(chunk=mk(n), score=0.0, rank=i) for i, n in enumerate(names, start=1)]


# ---------- BM25: the hand-worked example from the Phase 2 doc ----------

DOCS = [
    "reset password account",
    "ldap password error expired",
    "catalog item request",
    "change approval cab",
    "sla breach timer",
]


def bm25_by_hand(query, docs, k1=1.5, b=0.75):
    toks = [d.split() for d in docs]
    n_docs, avgdl = len(toks), sum(map(len, toks)) / len(toks)
    out = []
    for d in toks:
        score = 0.0
        for q in query:
            df = sum(q in t for t in toks)
            idf = math.log((n_docs - df + 0.5) / (df + 0.5))
            tf = d.count(q)
            score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(d) / avgdl))
        out.append(score)
    return out


def test_bm25_hand_computation_matches_library():
    lib = BM25Okapi([d.split() for d in DOCS]).get_scores(["ldap", "password"])
    hand = bm25_by_hand(["ldap", "password"], DOCS)
    assert [round(x, 4) for x in lib] == [round(x, 4) for x in hand] == [0.3462, 1.29, 0, 0, 0]


def test_bm25_negative_idf_is_floored():
    # 'password' is in 2 of 3 docs: raw idf = ln(1.5/2.5) < 0, library floors it to
    # 0.25 * average idf instead of letting a common word PENALISE a document.
    b = BM25Okapi([d.split() for d in ["password reset", "password expired", "catalog item"]])
    assert math.log(1.5 / 2.5) < 0
    assert b.idf["password"] == pytest.approx(0.25 * b.average_idf)


# ---------- RRF: the hand-worked example ----------


def test_rrf_hand_example():
    fused = rrf({"dense": ranked("A", "B", "C"), "sparse": ranked("C", "A")}, k=60)
    assert [f.chunk.id for f in fused] == ["A", "C", "B"]
    assert fused[0].score == pytest.approx(1 / 61 + 1 / 62)  # 0.032522
    assert fused[1].score == pytest.approx(1 / 63 + 1 / 61)  # 0.032266
    assert fused[2].score == pytest.approx(1 / 62)  # B absent from sparse: one term only


def test_rrf_weights_can_flip_the_order():
    fused = rrf(
        {"dense": ranked("A", "B", "C"), "sparse": ranked("C", "A")},
        k=60,
        weights={"sparse": 2.0},
    )
    assert [f.chunk.id for f in fused][:2] == ["C", "A"]  # 0.048660 vs 0.048652


def test_rrf_small_k_rewards_top_ranks_more():
    lists = {"x": ranked("A", "B"), "y": ranked("B", "A")}
    assert rrf(lists, k=1)[0].score == pytest.approx(1 / 2 + 1 / 3)
    assert [f.rank for f in rrf(lists)] == [1, 2]


def test_rrf_empty():
    assert rrf({"dense": [], "sparse": []}) == []


# ---------- Retriever with offline fakes ----------

TEXTS = {
    "printer": "printer paper jam toner spooler",
    "ldap": "LDAP error code 49 invalid credentials service account",
    "ritm": "sc_req_item requested item stuck waiting for approval",
    "sla": "SLA breach escalation timer business_percentage",
    "change": "change request CAB approval risk",
}


@pytest.fixture
def retriever():
    settings = Settings(_env_file=None, candidates_k=5, rerank_top_n=2)
    emb = HashEmbedder()
    chunks = [mk(k, v) for k, v in TEXTS.items()]
    store = VectorStore(None, "t", emb.dim)
    store.reset()
    store.upsert(
        [c.model_copy(update={"id": f"{i:016x}"}) for i, c in enumerate(chunks)],
        emb.embed_documents([c.indexed_text for c in chunks]),
    )
    bm25 = BM25Index([c.model_copy(update={"id": f"{i:016x}"}) for i, c in enumerate(chunks)])
    return HybridRetriever(settings, emb, store, bm25, WordOverlapReranker())


def test_hybrid_traces_all_four_stages(retriever):
    res = retriever.retrieve("LDAP error code 49")
    assert [t.name for t in res.trace] == ["dense", "sparse", "fused", "reranked"]
    assert len(res.final) == 2
    assert res.final[0].chunk.source == "ldap.md"


@pytest.mark.parametrize("mode,stages", [("dense", ["dense"]), ("sparse", ["sparse"])])
def test_single_modes_skip_fusion(retriever, mode, stages):
    res = retriever.retrieve("sc_req_item stuck", mode=mode, rerank=False)
    assert [t.name for t in res.trace] == stages
    assert res.final[0].chunk.source == "ritm.md"


def test_rank_lookup_and_debug_output(retriever):
    res = retriever.retrieve("SLA breach escalation")
    top = res.final[0].chunk
    assert res.rank_in("fused", top.id) is not None
    assert res.rank_in("nonexistent", top.id) is None
    text = format_trace(res)
    assert "== DENSE" in text and "== SPARSE" in text and "== FUSED" in text and "== FINAL" in text
