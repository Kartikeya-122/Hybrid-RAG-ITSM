"""Streamlit UI for the RAG API. It only talks HTTP to the API; it never imports the
pipeline, so it runs in its own small container.

    uv run --group ui streamlit run ui/app.py
"""

from __future__ import annotations

import os

import httpx
import streamlit as st
from render import REASONS, SIGNALS, anchor, link_citations, source_label, verdict_icon

API_URL = os.environ.get("API_URL", "http://127.0.0.1:8000")
TIMEOUT = httpx.Timeout(300.0, connect=5.0)  # local models take ~30 s per answer

st.set_page_config(page_title="ITSM Assistant", layout="wide")


@st.cache_data(ttl=10)
def health() -> dict | None:
    try:
        return httpx.get(f"{API_URL}/healthz", timeout=5.0).json()
    except httpx.HTTPError:
        return None


@st.cache_data(ttl=60)
def documents() -> dict | None:
    try:
        r = httpx.get(f"{API_URL}/v1/documents", timeout=10.0)
        return r.json() if r.status_code == 200 else None
    except httpx.HTTPError:
        return None


def ask(question: str, mode: str) -> tuple[dict | None, str | None]:
    try:
        r = httpx.post(
            f"{API_URL}/v1/ask", json={"question": question, "mode": mode}, timeout=TIMEOUT
        )
    except httpx.HTTPError as e:
        return None, f"Could not reach the API at {API_URL}: {e}"
    if r.status_code == 422:
        return None, "Please enter a question between 3 and 1000 characters."
    if r.status_code != 200:
        return None, r.json().get("detail", f"API error {r.status_code}")
    return r.json(), None


# --- sidebar ------------------------------------------------------------------------
with st.sidebar:
    st.header("Settings")
    mode = st.radio(
        "Retrieval",
        ["hybrid", "dense", "sparse"],
        help="hybrid = meaning-based (dense) + keyword (BM25) search, fused, then reranked.",
    )
    show_debug = st.toggle("Show claim checks", value=False)
    h = health()
    st.divider()
    if h is None:
        st.error(f"API unreachable at {API_URL}")
    else:
        (st.success if h["status"] == "ok" else st.warning)(
            f"API {h['status']}: {h['chunks']} chunks ({h['chunk_strategy']}), "
            f"LLM {'reachable' if h['llm_reachable'] else 'unreachable'}"
        )
        st.caption(f"Writer `{h['models'].get('generate', '?')}`")
    docs = documents()
    if docs:
        with st.expander(f"Indexed documents ({docs['total']})"):
            for d in docs["documents"]:
                st.caption(f"{d['source']} · {d['chunks']} chunks")

# --- main -------------------------------------------------------------------------------
st.title("ITSM knowledge assistant")
st.caption(
    "Answers only from the indexed documents, cites every sentence, and says when it doesn't know."
)

with st.form("ask"):
    question = st.text_input("Question", placeholder="Who approves an emergency change?")
    submitted = st.form_submit_button("Ask", type="primary")

if submitted and question.strip():
    with st.spinner("Retrieving, writing and checking the answer (local models: ~30 s)..."):
        result, error = ask(question.strip(), mode)
    st.session_state["result"], st.session_state["error"] = result, error

error, res = st.session_state.get("error"), st.session_state.get("result")
if error:
    st.error(error)
elif res:
    left, right = st.columns([3, 2])
    with left:
        if res["status"] == "answered":
            st.markdown(link_citations(res["answer"]))
        else:
            st.warning(res["answer"])
            st.caption(REASONS.get(res["refusal_reason"], res["refusal_reason"] or ""))
        st.caption(
            f"{res['retrieval_mode']} retrieval · {res['chunk_strategy']} chunks · "
            f"model {res['model'] or 'none'} · {res['llm_calls']} LLM calls · "
            f"{res['latency_ms'] / 1000:.1f} s" + (" · escalated" if res["escalated"] else "")
        )
    with right:
        conf = res.get("confidence")
        if conf:
            st.metric("Confidence", f"{conf['score']:.2f}", conf["label"])
            for key, text in SIGNALS.items():
                st.progress(min(max(conf[key], 0.0), 1.0), text=f"{key} {conf[key]:.2f}")
                st.caption(text)
            st.caption("A heuristic score, not a probability.")

    if show_debug and res["claims"]:
        st.subheader("Claim checks")
        st.dataframe(
            [
                {
                    "sentence": c["sentence"],
                    "verdict": verdict_icon(c["verdict"], c["kept"], c["is_gap"]),
                    "shown": c["kept"],
                    "why": c["reason"],
                }
                for c in res["claims"]
            ],
            use_container_width=True,
            hide_index=True,
        )

    st.subheader("Sources the model saw")
    for src in res["sources"]:
        st.subheader(
            source_label(src) + ("  · cited" if src["cited"] else ""),
            anchor=anchor(src["number"]),
            divider="gray" if src["cited"] else False,
        )
        st.caption(f"{src['title']} · rerank score {src['rerank_score']:+.2f}")
        with st.expander("Passage", expanded=src["cited"]):
            st.text(src["text"])
