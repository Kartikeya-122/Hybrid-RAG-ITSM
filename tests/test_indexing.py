import numpy as np

from rag.config import Settings
from rag.indexing.bm25_index import BM25Index, tokenize
from rag.indexing.embedder import HashEmbedder
from rag.indexing.vector_store import VectorStore
from rag.ingestion.dedup import deduplicate
from rag.ingestion.models import Chunk
from rag.ingestion.pipeline import chunks_path, fingerprint, ingest, load_chunks


def mk(i: int, text: str, source: str = "s.md") -> Chunk:
    return Chunk(id=f"{i:016x}", text=text, source=source, title="T", chunk_index=i)


def test_tokenizer_keeps_identifiers_and_parts():
    toks = tokenize("Table sc_req_item threw error 401 on glide.ui.autoclose.time")
    assert "sc_req_item" in toks and "req" in toks and "item" in toks
    assert "401" in toks and "glide.ui.autoclose.time" in toks and "autoclose" in toks


def test_bm25_finds_exact_identifier():
    chunks = [
        mk(1, "Catalog items are requested by users"),
        mk(2, "The sc_req_item table stores requested items"),
        mk(3, "Incidents have priority"),
    ]
    top = BM25Index(chunks).search("sc_req_item", k=3)
    assert top[0][0].id == chunks[1].id


def test_bm25_empty_index_and_no_match():
    assert BM25Index([]).search("x") == []
    assert BM25Index([mk(1, "hello world")]).search("zzz") == []


def test_dedup_drops_exact_and_near_duplicates():
    e = HashEmbedder()
    chunks = [
        mk(1, "Reset the service account password every 90 days."),
        mk(2, "Reset the service account password every 90 days!"),  # same after normalising
        mk(3, "Reset the service account password every 90 days. Notify the owner."),  # near
        mk(4, "Blackout windows prevent normal changes during quarter end."),
    ]
    vecs = e.embed_documents([c.indexed_text for c in chunks])
    res = deduplicate(chunks, vecs, threshold=0.85)
    assert [c.id for c in res.kept] == [chunks[0].id, chunks[3].id]
    assert len(res.dropped) == 2 and res.kept_vectors.shape == (2, e.dim)


def test_vector_store_roundtrip_in_memory():
    e = HashEmbedder()
    chunks = [mk(1, "printer jam paper"), mk(2, "firewall port denied")]
    store = VectorStore(None, "t", e.dim)
    store.reset()
    store.upsert(chunks, e.embed_documents([c.indexed_text for c in chunks]))
    assert store.count() == 2
    hit, score = store.search(e.embed_query("printer paper jam"), k=1)[0]
    assert hit.id == chunks[0].id and score > 0.5


def test_pipeline_end_to_end_and_indexes_in_sync(tmp_path):
    corpus = tmp_path / "corpus"
    corpus.mkdir()
    (corpus / "a.md").write_text("# A\n\n## One\n\n" + "printer jam paper tray. " * 10)
    (corpus / "b.md").write_text("# B\n\n## One\n\n" + "printer jam paper tray. " * 10)  # duplicate
    (corpus / "c.md").write_text("# C\n\n## Two\n\n" + "firewall port denied rule. " * 10)
    s = Settings(
        _env_file=None,
        index_dir=tmp_path / "idx",
        chunk_size_words=60,
        chunk_overlap_words=5,
        chunk_min_words=5,
    )
    report = ingest(s, HashEmbedder(), strategy="structure", corpus_dir=corpus, qdrant_path=None)
    assert report.documents == 3
    assert report.chunks_indexed == report.chunks_before_dedup - len(report.duplicates_dropped)
    assert report.duplicates_dropped and report.duplicates_dropped[0]["dropped"] == "b.md"
    saved = load_chunks(chunks_path(s.index_dir, "structure"))
    assert fingerprint(saved) == report.chunks_hash


def test_ingest_is_idempotent_ids(tmp_path):
    a = Chunk.make_id("x.md", "fixed", 0)
    assert a == Chunk.make_id("x.md", "fixed", 0) != Chunk.make_id("x.md", "fixed", 1)
    assert np.isclose(np.linalg.norm(HashEmbedder().embed_query("hello world")), 1.0)


def test_rebuild_on_disk_never_keeps_points_from_an_older_build(tmp_path):
    # Regression: qdrant-client local mode resurrected old points after delete+recreate,
    # so a rebuilt index silently served 4 chunks from an older build.
    def chunk(i: int) -> Chunk:
        return Chunk(id=f"{i:032x}", text=f"text {i}", source="a.md", title="A")

    store = VectorStore(tmp_path, "c", dim=2)
    store.reset()
    store.upsert([chunk(1), chunk(2), chunk(3)], np.array([[1.0, 0], [0, 1.0], [1.0, 1.0]]))
    store.close()

    store = VectorStore(tmp_path, "c", dim=2)
    store.reset()
    store.upsert([chunk(1)], np.array([[1.0, 0]]))
    store.close()

    store = VectorStore(tmp_path, "c", dim=2)
    assert store.count() == 1
    store.close()
