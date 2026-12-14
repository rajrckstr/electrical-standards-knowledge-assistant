# Project Map

## Purpose
Small demo application in demo/ingestion-pipeline showing how a RAG ingestion + query pipeline behaves on the learner's electrical-standards corpus.

## Requirements
Stated by learner:
- Parser: parse PDF and Markdown files
- Chunking: implement a chunking strategy
- Embedding: embed chunks into vectors
- Vector store: Chroma for local development, Qdrant for production-grade
- Query: answer the learner's questions
- Evals: golden sets + RAGAS metrics ("RGAS" interpreted as RAGAS; unconfirmed)

## Components
Existing (verified):
- demo/ingestion-pipeline/README.md (empty), demo/ingestion-pipeline/src/ (empty)
- docs/corpus/: 19 PDFs, Table_B-52-*.pdf = IEC 60364-5-52:2009 (LV) tables, text-based. Four shapes:
  - B.52.1, B.52.1.1: installation reference methods (descriptive)
  - B.52.2–B.52.13: ampacity in amperes; rows = CSA (copper and aluminium sections), columns = installation methods; title carries insulation, loaded conductors, conductor/ambient temperatures
  - B.52.14–B.52.15: ambient air / ground temperature correction factors
  - B.52.17, B.52.19, B.52.20: grouping reduction factors (2 pages each)
  - Verified with pdfplumber: extract_tables() returns whole columns as single newline-joined cells; blank cells vanish (misalignment, e.g. B.52.2 Al D2); spurious None columns (B.52.4); decimal commas.
- demo/ingestion-pipeline/docs/*.md (moved from docs/corpus/ 2026-12-14; source_refs removed from frontmatter by learner, observed 2026-12-10): 12 MV calculation-spec docs (01_network_supply_impedance … 12_protection_device_parameters). YAML frontmatter (doc_id, title, calculation, microservice, source_refs, standards_cited_in_sources, tags); numbered ## sections (e.g. CS-02 · …). Describe the learner's org's code implementations, citing IEC 60909, 60287, 60502-2, 60949, etc.
- Repo root requirements.txt: httpx, openai, python-dotenv, fastapi, pydantic, tenacity, tiktoken, streamlit
- demo/app/ exists (separate Q&A demo; not inspected in detail)

## Main Flow
Current focus (learner decision 2026-12-06): Markdown files only; table PDFs parked.
Md chunking — IMPLEMENTED 2026-12-11 (demo/ingestion-pipeline/src/chunking/chunking.py):
  Learner's decisions: structure-aware, one chunk per heading section via learner's chunk_markdown (heading path per chunk, never spans sections); metadata doc_id, title, chunk_id, section_id, section_title, standards, microservice, doc_type; chunk_id = sha1(source|normalized text)[:16].
  AI-proposed additions approved by learner: parse YAML frontmatter into metadata and strip from text; section_id via regex on ## line (e.g. NSI-01), intro chunk section_id = "{doc_id}-intro"; prepend heading path to chunk text; no size split (chunks up to ~1900 chars); `source` = file name metadata (matches golden source); snake_case keys; doc_type = calc_spec; chunk_id hashes final embedded text; ignore # lines inside code fences.
  Deferred: storage format of `standards` list (depends on Chroma version).
Md corpus facts (verified): 12 files, 74 ## sections, 26–296 words each (median 87); each section opens with a "Calculation: …" sentence, then formula code blocks, symbol/value lists, implementation notes; cross-references by doc_id/section id (MV-FIA, SCC-04; 83 distinct ids). Token sizes (tiktoken cl100k): sections 48–648, median 170; intros 53–155. No ### headings.

Learner's proposed stages (proposed, not yet confirmed):
- Parse: pdfplumber for PDFs; plain read for .md
- Chunk: tables -> row serialization (one row = one chunk); .md -> structure-aware
  Learner plan doc (~/Downloads/rag_table_chunking_explorer.html, proposed, synthetic data): one chunk per size row with context injection + full column-path labels + "not rated" lines; header fill (left/above) after dropping empty columns; row classification; validation gate (row count, sizes, monotonic, le_rules, dash pattern) with per-table config; query size filter; lookup() returns exact value from parsed table (LLM only phrases/cites); optional parent/child summary chunks.
  Not yet reconciled with real pdfplumber output for B.52.2–5 (see Components).
- Metadata (learner-proposed fields for tables): source, no_of_conductors, insulation_type, conductor_type, conductor_temperature, ambient_temperature, ground_temperature, method_of_installation, conductor_material, conductor_layout, conductor_arrangement, number_of_trays. Not finalized.
  AI-proposed additions (not accepted yet): csa_mm2 (numeric), standard, voltage_level, table_id, table_kind, numeric temperatures; md: doc_id, title, section_id, section_title, standards, tags, microservice, doc_type.
- Retrieval (IMPLEMENTED for eval only): embed question (same model) -> Qdrant top-5, no filters. Generation: not built.
- Hybrid retrieval — IMPLEMENTED 2026-12-12 (learner: hybrid, RRF, rank_bm25, show per-chunk ranks): src/retrieval/bm25.py (tokenize: lowercase, split non-alphanumerics, no stemming, stopwords; BM25Index = BM25Okapi k1 1.5/b 0.75 over payload text scrolled from md_calc_specs, rebuilt each run); src/retrieval/hybrid.py (rrf_fuse 1/(k+rank), k=60, top 20 per list, BM25-score-0 chunks excluded; hybrid_search ranks all chunks with dense/bm25 rank+score). No sparse vectors in Qdrant; dense collection unchanged. Note: Qdrant built-in RRF uses 1/(rank+k-1), default k=2.
- Query (learner): embed question (same model) -> search store with metadata filter -> ? generation. Learner wants a clarifying question when required params (e.g. loaded conductors) are missing; detection mechanism: ?
- Embed: OpenAI text-embedding-3-small
- Store: Qdrant only, local folder — IMPLEMENTED (collection md_calc_specs, 1536/cosine, payload = metadata + text, UUIDv5 point ids). Chroma comparison deferred.
- Updates (learner, proposed): soft delete — deleted_at payload field; on document change, tombstone that document's chunks then re-ingest it; queries filter out tombstoned chunks. Learner (2026-12-10): change detection and re-ingestion out of scope for the demo; deleted_at proposed to be dropped for now. Qdrant ID conversion: AI proposed UUIDv5 (pending approval).
- Ingestion idempotency (learner): chunk_id = sha1(f"{source}|{normalized lowercase text}")[:16]. Learner also wants ingestion to re-run only when documents change (mechanism: ?)
- Evals (learner): golden set -> LLM-as-judge scoring both retrieval and generation with custom rubrics (accuracy, groundedness, format, answer relevancy). Deterministic retrieval check via source section ids: suggested by AI, not chosen.
Earlier sketch:
files -> parse -> chunk -> embed -> store (Chroma | Qdrant) -> query -> answer
golden set -> evals (RAGAS) -> metrics
All interfaces and mechanisms: ?

## Data and Trust Boundaries
Embeddings: OpenAI text-embedding-3-small (learner). Existing repo code calls OpenAI via base_url https://openai.vocareum.com/v1 with OPENAI_API_KEY from root .env (gitignored); embeddings support through that proxy unverified. Qdrant local folder (proposed path demo/ingestion-pipeline/qdrant_data/, not gitignored).

## Build and Deployment
IMPLEMENTED 2026-12-11 (run from demo/ingestion-pipeline, deps in demo/ingestion-pipeline/requirements.txt installed into root .venv):
- Tests: ../../.venv/bin/python -m pytest   (tests/test_chunking.py 10 + tests/test_hybrid.py 11 offline tests)
- Ingest: ../../.venv/bin/python -m src.ingest   (12 files -> 86 chunks -> Qdrant md_calc_specs; re-run: 0 new, 86 overwritten)
- Retrieval eval: ../../.venv/bin/python -m evals.retrieval_eval [--mode dense|hybrid] [--compare <report.md|.json>]   (Hit@k/Recall@k, k=1/3/5, section + file level; writes evals/results/retrieval[_hybrid]_<ts>.md (summary, by difficulty, overview, per-question rank tables incl. missed expected sections at real rank) + .json sidecar; terminal prints summary only; older .txt reports kept)
- Modules: src/chunking/chunking.py, src/embedding/embedding.py (text-embedding-3-small via Vocareum base_url, OPENAI_BASE_URL override), src/vector_store/store.py (QdrantClient(path=qdrant_data), UUIDv5 point ids, query_points), src/ingest.py, evals/retrieval_eval.py
- Generate answers: ../../.venv/bin/python -m evals.generate_answers [--top-k N]   (default top 3 (learner, 2026-12-13); hybrid top-k -> gpt-4o-mini temp 0 JSON mode via Vocareum; src/generation/prompt.py (learner's STRUCTURED_COT_PROMPT) + llm.py; writes evals/results/answers_<ts>.jsonl (judge input, includes context texts) + .md; no-LLM checks: JSON, refusal, citations outside context, example-id copies, expected section cited)
- Validation harness: ../../.venv/bin/python -m evals.validate [questions.jsonl]   (src/answer.py answer(question, k=3) end to end; per-question ✓/✗ cited source, facts matched (substring), latency; Source-match total)
- Main entry point: python mp2_rag.py ["question"] [--k 3] [--show-context] [--json] [--reingest]   (checks .env for OPENAI_API_KEY + OPENAI_BASE_URL; auto-ingests if collection empty; prompt loop if no question; wraps src/answer.answer())
- Notebook: demo/ingestion-pipeline/pipeline_walkthrough.ipynb (kernel = root .venv; holds Qdrant lock until Close cell)
- Not gitignored: demo/ingestion-pipeline/qdrant_data/, evals/results/ (learner to decide)
Earlier plan (learner, 2026-12-10): demo/ingestion-pipeline/src/chunking/chunking.py, src/embedding/embedding.py, src/vector_store/store.py; Qdrant point ID = UUIDv5(chunk_id) (learner chose option A).

## Unknowns
- Language/stack for the demo (Python implied by pdfplumber; not explicitly confirmed)
- Query path (in progress)
- Row serialization format; footnote handling
- Chunk ID scheme; handling changed/removed source rows
- Golden set (GS-019 section CAR-01 -> CAR-02 by learner 2026-12-11): demo/ingestion-pipeline/evals/golden_set.jsonl (20 items, learner-specified fields); scoring of must_include/must_not_include: ?
- Where parsed tables are stored for lookup(); how a query selects among 12 ampacity tables
- Row reconstruction / column alignment from pdfplumber output
- PDF parsing approach (corpus is table-heavy)
- Chunking strategy
- Embedding model/provider
- How Chroma vs Qdrant is selected
- Query/answer generation approach and LLM
- Golden set format and source; which RAGAS metrics
