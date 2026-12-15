"""Poke at the Phase 1 indexes to see embeddings and BM25 in action.

uv run python scripts/explore.py sim "reset my password" "I forgot my login credentials"
uv run python scripts/explore.py search "sc_req_item" --strategy structure
uv run python scripts/explore.py chunks incident/inc-priority-matrix-copy-2019.md --strategy fixed
"""

from __future__ import annotations

import argparse
import logging
import warnings

from rag.config import get_settings
from rag.indexing.bm25_index import BM25Index
from rag.indexing.embedder import SentenceTransformerEmbedder
from rag.indexing.vector_store import VectorStore
from rag.ingestion.pipeline import chunks_path, load_chunks

warnings.filterwarnings("ignore")
logging.disable(logging.INFO)


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s_sim = sub.add_parser("sim", help="cosine similarity between two texts")
    s_sim.add_argument("a")
    s_sim.add_argument("b")
    s_search = sub.add_parser("search", help="dense vs BM25 top results")
    s_search.add_argument("query")
    s_search.add_argument("-k", type=int, default=3)
    s_chunks = sub.add_parser("chunks", help="print the chunks of one source file")
    s_chunks.add_argument("source")
    for p in (s_search, s_chunks):
        p.add_argument("--strategy", default="structure")
    args = ap.parse_args()

    settings = get_settings()
    if args.cmd == "sim":
        e = SentenceTransformerEmbedder(settings.embedding_model)
        va, vb = e.embed_documents([args.a, args.b])
        print(f"cosine similarity = {float(va @ vb):.4f}  (dim={e.dim})")
    elif args.cmd == "chunks":
        for c in load_chunks(chunks_path(settings.index_dir, args.strategy)):
            if c.source == args.source:
                print(
                    f"--- chunk {c.chunk_index} | heading={c.heading!r} | page={c.page} "
                    f"| {len(c.text.split())} words"
                )
                print(c.text, "\n")
    else:
        chunks = load_chunks(chunks_path(settings.index_dir, args.strategy))
        e = SentenceTransformerEmbedder(settings.embedding_model)
        store = VectorStore(settings.qdrant_path, args.strategy, e.dim)
        print(f"== DENSE (embeddings, cosine) top {args.k}")
        for c, score in store.search(e.embed_query(args.query), args.k):
            print(f"  {score:.3f}  {c.source} [{c.heading}]")
        print(f"== SPARSE (BM25) top {args.k}")
        for c, score in BM25Index(chunks).search(args.query, args.k):
            print(f"  {score:6.2f}  {c.source} [{c.heading}]")


if __name__ == "__main__":
    main()
