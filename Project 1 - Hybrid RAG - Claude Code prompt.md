# Project: Production-Grade RAG with Hybrid Search, Citations and Evals

You are my senior AI engineer and my teacher at the same time. We are going to build this project together, and I am learning AI engineering through it. Treat me as a beginner: I know Python and general software engineering (APIs, databases, Git), but I am new to embeddings, retrieval, RAG, and LLM evaluation. Your job is to **build working, production-quality code** and also **teach me everything you do, as you do it**, through written documentation in the repo.

The code is half the deliverable. The teaching documentation is the other half and is just as important.

---

## 1. What we are building

A Retrieval-Augmented Generation (RAG) system that:

- ingests a corpus of documentation (markdown, text, HTML, PDF),
- chunks it with three switchable chunking strategies,
- indexes it with **both** dense vector search (embeddings) and sparse keyword search (BM25),
- fuses both result lists with Reciprocal Rank Fusion (RRF), then reranks,
- generates grounded answers with inline citations like [1], [2],
- verifies that each citation actually supports its claim,
- says "I don't know" honestly when the corpus doesn't contain the answer,
- is measured by an evaluation suite (golden Q&A set + metrics),
- is served via a FastAPI API with a simple Streamlit UI, and runs with Docker Compose.

**Corpus:** use IT service management style documentation, because my day job is ServiceNow (ITSM, ITOM, service catalog). Use publicly available material or write realistic sample knowledge-base articles yourself (incident handling, change management, catalog items, SLAs, assignment rules, troubleshooting guides). **Never use confidential company data.** The corpus should have specific terms (field names, error codes, table names like `sc_req_item`) so that it shows why keyword search matters next to semantic search.

**Tech stack (adjust only with a written reason):** Python 3.11+, an embedding model (OpenAI `text-embedding-3-small` or a local sentence-transformers model), ChromaDB or Qdrant, `rank_bm25`, a cross-encoder reranker (e.g. a small sentence-transformers cross-encoder), an LLM for generation (keep the provider behind an interface so I can switch between Anthropic, OpenAI or Gemini), FastAPI, Streamlit, Pydantic, pytest, Docker Compose.

Before writing any code, ask me which API keys I have available, and design around that. Default to cheap models while developing.

---

## 2. How you must work

1. **Work in phases** (listed in section 4). Finish one phase completely, including its documentation and its interview Q&A, before starting the next.
2. **Stop at the end of every phase.** Give me a short summary, tell me which doc to read, and wait for me to say "continue" before starting the next phase. I may ask questions first.
3. **Before each phase,** tell me in 3–5 lines what the phase will do and what I'll learn.
4. **Keep the code clean and typed:** Pydantic models for data structures, small functions, docstrings, and comments that explain *why* rather than *what*.
5. **Write tests** for every non-trivial component, and run them. Don't tell me something works unless you ran it.
6. **Secrets:** never hard-code keys. Use a `.env` file (git-ignored) and commit a `.env.example`.
7. **Commit after each meaningful step** with clear messages, so the Git history also tells the story.
8. **Be honest.** If something is a simplification of what real production systems do, say so in the docs and explain what the production version would look like.

---

## 3. The teaching documentation (mandatory)

Create a `docs/learning/` folder. For **each phase**, write one file: `docs/learning/phase-NN-<short-name>.md`.

Inside each phase file, **every significant step** you take gets its own section with exactly these five parts:

### Step X: <name>

**1. What we are doing**
Plain-language description of the step and where it fits in the overall system. One or two short paragraphs.

**2. The approach and why we chose it**
What approach we took, which alternatives existed, and why we picked this one. Be explicit about the trade-offs (cost, latency, accuracy, complexity). A small comparison table is welcome when there are two or more real options.

**3. The principles behind the approach**
The underlying ideas that make the approach work. For example: why cosine similarity measures semantic closeness, why overlap in chunking preserves context, why ranks fuse better than raw scores. Explain the general principle so I could apply it outside this project.

**4. The topic, taught properly**
Teach the whole topic like a good teacher would, from zero:
- start with intuition and a real-world analogy,
- then the actual mechanics (with a small worked example using concrete numbers where it helps, e.g. compute an RRF score by hand for three documents),
- then **show the real code from this repo** that implements it (quote the relevant snippet with its file path) and walk through it line by line where it matters,
- end with common mistakes and how to spot them.

**5. How to see it working**
The exact command(s) I can run to see this step in action, and what output to expect.

### At the end of every phase file: Interview Questions & Answers

After documenting the phase, add a section `## Interview Questions & Answers` with **15–25 questions and full answers**, split into:

- **Concept questions:** about the topics used in this phase (e.g. "What is the difference between dense and sparse retrieval?", "Why does BM25 beat embeddings for error codes?").
- **Project questions:** about the decisions in *this* project, the way an interviewer would ask after reading my resume (e.g. "Why did you choose RRF instead of a weighted score sum?", "How would this scale to 10 million documents?", "What would you change in production?").
- **At least 3 harder follow-up questions** that probe deeper or test trade-off thinking.

Answers should be complete but speakable: the way I'd actually answer out loud in an interview, 3–8 sentences, with a concrete example from the project where possible.

### Other docs to keep updated throughout

- `docs/DECISIONS.md`: a running decision log. One entry per decision: date, decision, alternatives considered, reason, consequences.
- `docs/GLOSSARY.md`: every technical term introduced, with a one-to-two-line definition and a link to the phase doc where it's taught.
- `docs/ARCHITECTURE.md`: the system architecture with a Mermaid diagram, updated as the system grows.
- `README.md`: written like internal documentation for a new teammate (what it is, how to run it, architecture summary, eval results). Not like a tutorial.

---

## 4. Phases

### Phase 0: Project setup
Repo structure, virtual environment, dependency management, config loading, `.env.example`, LLM provider interface, logging, pytest setup, Makefile or task runner. Teach: why the project is structured this way, why a provider abstraction matters.

### Phase 1: Corpus, ingestion and chunking
- Create or collect the ITSM documentation corpus (aim for 30–60 documents of varied length and format).
- Multi-format loader (md, txt, html, pdf) that normalizes to clean text plus metadata (source, section heading, page).
- Three chunking strategies, switchable by config: fixed-size with overlap, structure-aware (split by headings), and semantic (split on topic shifts using embedding similarity).
- Embed chunks and store them in the vector database with metadata. Build the BM25 index over the same chunks and keep both in sync.
- Near-duplicate detection before inserting chunks.

Teach: what embeddings are and how they're created, vector similarity (cosine vs dot product), what a vector database does and how approximate nearest neighbour search works at a high level, why chunk size matters, tokenization basics.

### Phase 2: Hybrid retrieval
- Dense retrieval (top-k by cosine similarity).
- Sparse retrieval with BM25.
- Reciprocal Rank Fusion with configurable weighting.
- Cross-encoder reranking of the top ~20 down to the top ~5.
- A debug mode that shows each stage's ranking for a query so I can see what each layer contributes.

Teach: TF-IDF and BM25 from first principles (with a hand-computed example), why dense and sparse fail differently, RRF maths, bi-encoders vs cross-encoders, precision vs recall.

### Phase 3: Grounded generation and citations
- Grounded generation prompt with numbered context blocks and citation rules.
- Citation parsing and verification (does chunk [n] actually support the claim it's attached to?).
- A composite confidence score: retrieval confidence, citation coverage, answer completeness.
- An honest "I don't know" path when retrieval confidence is low: say what was found, what wasn't, and which documents might help.

Teach: why LLMs hallucinate, what "grounding" means, prompt design for RAG, LLM-as-judge (and its weaknesses), structured outputs.

### Phase 4: Evaluation framework
- A golden Q&A set of 50+ questions written against the corpus: simple lookups, multi-hop questions, questions with no answer in the corpus, and ambiguous questions. I should review and approve this set.
- Automated metrics: answer correctness, faithfulness, retrieval relevance (recall@k, MRR), citation accuracy.
- A comparison run: the three chunking strategies, and hybrid vs dense-only vs sparse-only. Produce a results table and a short write-up of what the numbers mean.

Teach: why evaluation is the core of AI engineering, offline vs online evaluation, each metric and its limitations, why the golden set must be human-verified, how to avoid fooling yourself with your own eval.

### Phase 5: API, UI and containerization
- FastAPI: `POST /v1/ask`, `POST /v1/ingest`, `GET /v1/documents`, with OpenAPI docs.
- Streamlit UI: ask a question, see the answer with clickable citations, retrieved chunks, confidence breakdown, and a hybrid vs dense-only toggle.
- Docker Compose (API, vector DB, UI) plus a seed script so anyone can run it in one command.

Teach: async APIs, request validation, containers and Compose basics, how to make a portfolio project reproducible.

### Phase 6: Security pass
- Test the system against **indirect prompt injection**: plant a document in the corpus that contains instructions ("ignore previous instructions and…") and show what happens.
- Add defences (clear separation of instructions and context, output checks, and any other reasonable mitigations) and re-test.
- Document attacks tried, results before and after, and what remains unsolved.

Teach: prompt injection (direct vs indirect), why RAG systems are exposed to it, defence-in-depth, why no defence is complete.

### Phase 7: Portfolio polish
- Final eval run and results table in the README.
- A case-study write-up in `docs/CASE_STUDY.md`: problem, approach, key decisions, numbers, what I'd do next.
- A script for a 3–4 minute demo video I can record.
- A final `docs/learning/INTERVIEW_MASTER.md` that collects the best 30 questions across all phases, plus a 60-second and a 3-minute verbal explanation of the whole project.

---

## 5. Rules for the numbers

Every metric in the README or case study must come from an eval run that exists in the repo and can be re-run. Never invent or round up numbers. If results are weak, say so and explain why; that is a better interview story than fake results.

---

## 6. Start now

Begin by asking me which API keys I have. Then propose the repo structure and the Phase 0 plan, and wait for my go-ahead.
