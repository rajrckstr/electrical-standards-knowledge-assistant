# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Scope

This file covers `demo/ingestion-pipeline/`, a RAG pipeline over 12 Markdown calculation specs in `docs/` (MV short-circuit, impedance, cable sizing, thermal withstand, relays). Run everything from this directory. The repo root `src/` and `demo/app/` are separate earlier work and are not used here.

## Commands

Setup: create a venv at the repo root, `pip install -r requirements.txt`, then `cp .env.example .env` in this directory and set `OPENAI_API_KEY` (and `OPENAI_BASE_URL`, which has no default in code). `.env` is found by walking up from the current working directory.

```bash
python -m pytest                                  # offline tests, no API calls
python -m pytest tests/test_hybrid.py::test_rrf_scores_and_order   # single test

python mp2_rag.py --ingest                        # build qdrant_data/ (required before anything else; drops and rebuilds)
python mp2_rag.py "question"                      # one question (no args = prompt loop); --show-context, --json, --k N
python mp2_rag.py --validate [golden|predefined]  # same as python -m evals.validate

python -m evals.validate [questions.jsonl]        # end-to-end: cited-source check + fact substring match
python -m dashboard.server                        # experiment journal at http://127.0.0.1:8765 (tabs per golden set, Hit/Recall/Precision at k=1/3/5, golden set question view, observations, Run button)
python -m evals.retrieval_eval --mode hybrid      # Hit/Recall/Precision@k (k=1,3,5), saved to evals/eval_runs.db; --note, --compare <run id>, --report
python -m evals.retrieval_eval --mode fusion      # RAG-Fusion experiment (question + 3 cached paraphrases)
python -m evals.run_store --list                  # stored eval runs
python -m evals.run_store --backfill-golden       # tag untagged runs with the golden set whose questions they match
python -m evals.generate_answers                  # writes answers_<ts>.md/.jsonl to evals/results/
```

Everything except `pytest` calls the OpenAI API. There is no linter or build step.

## Architecture

Query path: `mp2_rag.py` → `src/answer.py:answer()` → `retrieve()` (embed question, `hybrid_search`) → `generate_answer()` (gpt-4o-mini, JSON mode, temperature 0) → `resolve_citations()`.

- **Chunking** (`src/chunking/chunking.py`): one chunk per Markdown heading, never spanning sections, and fenced code is never split on `#` lines. Every `##` heading must look like `NSI-01 · Title`, because the id part becomes `section_id` and `build_chunks` raises if it doesn't match. The text before the first `##` gets `<doc_id>-intro`. Metadata comes from each file's YAML front matter. `chunk_id` is a hash of the source file plus the normalized text, so editing a chunk changes its id.
- **Vector store** (`src/vector_store/store.py`): embedded Qdrant in the local folder `qdrant_data/` (git-ignored), collection `md_calc_specs`, 1536-dim cosine vectors. Point ids are UUIDv5 of `chunk_id` under a fixed namespace. Changing the namespace re-ids every point.
- **Hybrid retrieval** (`src/retrieval/`): the BM25 index (`rank_bm25`) is built in memory on first use by scrolling every payload out of Qdrant, so it is never persisted. Dense and BM25 rankings are fused with RRF (k=60, top-20 depth). `hybrid_search` returns every chunk: fused ones first, then the rest in dense order. A BM25 score of 0 earns no RRF credit. The tokenizer keeps identifiers like `Ik3max` whole, and `tests/test_hybrid.py` pins that behavior.
- **RAG-Fusion** (`src/retrieval/multi_query.py`, eval only, not adopted: see `mp2_reflection.md`; `answer()` still uses plain hybrid): gpt-4o-mini writes 3 paraphrases at temperature 0, each query runs `hybrid_search`, and the per-query rankings are fused again with RRF. Paraphrases are cached in `evals/query_variants.jsonl`, keyed by question, model and prompt hash. Changing `VARIANT_PROMPT` or `N_VARIANTS` regenerates them on the next run. `fuse_query_rankings` is pure and tested offline.
- **Generation** (`src/generation/`): the prompt in `prompt.py` restricts the model to the retrieved chunks and requires a `[chunk_id | section_id | source]` citation on every factual sentence. Output must be a JSON object with `reasoning`, `answer`, `citations` and `missing_information`. With nothing relevant, the model must answer exactly `"I don't know the answer."` (`REFUSAL`). Citations to chunks that were not in the context land in `invalid_citations` and never count as a source hit. The few-shot examples in the prompt use real-looking chunk ids from sections the golden set doesn't test (NSI-03, VD-01, VD-02). If you change those examples, update `EXAMPLE_CHUNK_IDS` too, because `check_answer` uses it to flag a model that copies an example citation.
- **Testability**: `answer(question, k, retriever=..., llm=...)` accepts fakes, and the tests use them. Use that rather than patching the OpenAI client.

## Gotchas

- **One process at a time.** Local-folder Qdrant allows a single client. `answer.py` keeps its client open until exit. A second process, or the open notebook kernel (`pipeline_walkthrough.ipynb`), gives "Storage folder … is already accessed".
- **Two ingest paths.** `mp2_rag.py --ingest` rebuilds the collection from scratch. `python -m src.ingest` only upserts, so chunks from deleted or edited text stay behind, and it also prints the full chunk list.
- **Re-ingest after any change** to chunking or `docs/`. Retrieval reads whatever is in `qdrant_data/`.
- **Golden set versioning** (`evals/golden_sets/CHANGELOG.md`): `evals/golden_set.jsonl` is the live set. To change it, copy it to `golden_sets/golden_set_vN.jsonl` (frozen, never edited), set `GOLDEN_VERSION` in `evals/retrieval_eval.py`, and add a CHANGELOG entry. `tests/test_retrieval_eval.py` fails if the live file and the frozen copy differ. Reports record the version and a fingerprint, and `--compare` warns when the baseline used a different golden set.
- **Question file schema** accepts `expected_source` or `source` (list, first entry used), and `expected_facts` or `must_include`. Fact matching is a case-insensitive exact substring, so wording differences such as `Eq. (10)` vs `Eq. 10` count as misses.
- **Eval runs live in `evals/eval_runs.db`** (SQLite, `evals/run_store.py`), one row per run with the full record as JSON. `retrieval_eval` writes report files only with `--report`. `evals/results/` now holds only the answer reports (`generate_answers`) and three old `.txt` reports. Generated artifacts: don't edit them.
- **Dashboard** (`dashboard/server.py`): stdlib `ThreadingHTTPServer` on 127.0.0.1 that rejects other `Host` headers. The Run button starts `evals.retrieval_eval` as a subprocess, so the server never opens Qdrant. One run at a time, and a lock error shows as a hint in the UI. A new mode added to `MODES` in `retrieval_eval.py` appears in the technique dropdown automatically. Each run row also holds `observation` and `verdict` (baseline/kept/removed/testing), saved by `PATCH /api/runs/<id>`; `connect()` adds these columns to an older database. Rows with `source = 'recorded'` (the cross-encoder rerank, run #11) were typed in from notes: headline numbers only, `items` is empty. Runs from before golden set v1 carry `golden_version = 'before v1'`.
