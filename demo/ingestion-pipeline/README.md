# MV calc-spec RAG pipeline (demo)

Retrieval-augmented question answering over 12 Markdown calculation specs (MV short-circuit, impedance, cable sizing, thermal withstand, relays) in `docs/`.

```
Markdown → structure-aware chunks (86) → OpenAI embeddings → Qdrant (local)
question → hybrid retrieval (dense + BM25, RRF) → top 3 chunks → gpt-4o-mini (grounded JSON answer with citations)
```

## Setup

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r demo/ingestion-pipeline/requirements.txt
```

Create `.env` in `demo/ingestion-pipeline` from the template (it is git-ignored):

```bash
cp .env.example .env    # then set OPENAI_API_KEY
```

```
OPENAI_API_KEY=...
OPENAI_BASE_URL=https://openai.vocareum.com/v1
```

The code looks for `.env` starting from the folder you run in and moving up, so this file takes priority over a `.env` in the repository root.

All commands below run from `demo/ingestion-pipeline` with the virtual environment active:

```bash
cd demo/ingestion-pipeline
```

## First time: build the vector store

```bash
python mp2_rag.py --ingest
```

Parses the 12 Markdown files in `docs/`, splits them into 86 chunks, embeds them with text-embedding-3-small and stores them in the Qdrant collection `md_calc_specs` in `qdrant_data/`. It prints chunks per file and the number of points stored. Re-running it rebuilds the collection from scratch (no duplicates). Asking a question before this step stops with a message to run it.

## Ask a question (main entry point)

```bash
python mp2_rag.py                                  # prompt loop; blank line, exit or quit ends it
python mp2_rag.py "How is Ik3max calculated?"      # one question
python mp2_rag.py --show-context "..."             # also print the 3 retrieved chunks
python mp2_rag.py --json "..."                     # raw result dict
python mp2_rag.py --k 5 "..."                      # chunks given to the LLM (default 3)
python mp2_rag.py --ingest                         # (re)build the vector store from docs/, then exit
python mp2_rag.py --validate                       # validation harness: golden set + predefined questions
python mp2_rag.py --validate predefined            # only the 5 predefined questions (or: golden)
```

On start it checks `.env` and that the vector store is built, then answers with hybrid retrieval and a cited gpt-4o-mini answer. Each answer shows the sources (section · file), any missing information, latency and tokens. Close the notebook kernel first: only one process can open `qdrant_data/`.

## Run commands

| Step | Command | What it does |
|---|---|---|
| 1. Tests | `python -m pytest` | 53 offline tests (no API calls) |
| 2. Ingest | `python mp2_rag.py --ingest` | Builds the vector store: 86 chunks from `docs/` embedded into `qdrant_data/`. Required once before steps 3–5. |
| 3. **Validation harness** | `python -m evals.validate` | Answers each golden question end to end and prints, per question: cited source ✓/✗, facts matched, latency. Ends with `Source-match: N/21`. |
| | `python -m evals.validate path/to/questions.jsonl` | Same, on another question file |
| | `python mp2_rag.py --validate [golden\|predefined]` | Same harness on the golden set and `evals/predefined_questions.jsonl` (5 questions not in the golden set); no argument runs both |
| 4. **Experiment journal** | `python -m dashboard.server` | Opens http://127.0.0.1:8765: one tab per golden set (scores on different sets are not comparable), one row per run with Hit rate, Recall and Precision (sections or files, top 1 / 3 / 5), your observation and a verdict (baseline / kept / removed / testing). A second view lists every golden set question with the rank of each expected section in two runs side by side (filter: watch list, changed); click a question for its top chunks with their RRF score and dense / BM25 ranks. Select a run to edit its observation and see what moved. Run button for dense / hybrid / fusion. Standard library only. |
| | `python -m evals.retrieval_eval --mode hybrid --note "what changed"` | Same retrieval eval from the terminal: Hit@k / Recall@k / Precision@k (k = 1, 3, 5) at section and file level. Saved as a run in `evals/eval_runs.db`; `--compare <run id>`; `--report` also writes the old Markdown file |
| | `python -m evals.retrieval_eval --mode fusion --compare <run id>` | RAG-Fusion experiment (tried, not adopted, see mp2_reflection.md): question + 3 cached LLM paraphrases (`evals/query_variants.jsonl`), hybrid per query, fused with RRF. Shows a watch list of expected-section ranks (GS-001, 015, 017, 018, 021) |
| 5. Answer report | `python -m evals.generate_answers` | All golden answers with their context, citations and checks; writes `evals/results/answers_<timestamp>.md` and `.jsonl` |
| 6. Walkthrough | open `pipeline_walkthrough.ipynb` | Every step cell by cell (needs `pip install ipykernel tiktoken`; select the `.venv` kernel) |

`mp2_rag.py` and steps 2–6 call the OpenAI API: a full validation run is 20 embeddings + 20 gpt-4o-mini calls (about 31k input tokens).

## Question file format

One JSON object per line. The harness accepts either field style:

| Field | Required | Alternative name |
|---|---|---|
| `id` | yes | |
| `question` | yes | |
| `expected_source` (file name, e.g. `01_network_supply_impedance.md`) | yes | `source` (list; first entry used) |
| `expected_facts` (strings expected in the answer) | no | `must_include` |

The golden set is `evals/golden_set.jsonl` (20 questions: 14 easy, 4 medium, 2 hard).

## Current results (golden set v3, 21 questions)

| Measure | Result |
|---|---|
| Source-match (expected file cited) | 20/20 on v2 (v3 with GS-021 not yet run) |
| Facts matched (case-insensitive substring) | about 50/66 |
| Retrieval, hybrid: section Hit@1 / Recall@3 | 0.90 / 0.94 |
| Retrieval, hybrid: Precision@3, section (best possible) / file | 0.41 (0.46) / 0.86 |
| Latency per question | about 3–7 s |

## Notes

- **Fact matching is exact substring.** Several misses are wording differences, not wrong answers (for example `Eq. (10)` in the expected facts vs "Eq. 10" in the answer).
- **One process at a time.** Qdrant runs in local folder mode, which allows a single client. Close the notebook (its *Close* cell, or restart the kernel) before running a command, or you will get "Storage folder … is already accessed".
- **Grounding.** The answer prompt (`src/generation/prompt.py`) restricts the model to the retrieved chunks, requires a citation per factual sentence, answers exactly "I don't know the answer." when nothing relevant was retrieved, and reports gaps in `missing_information`. Citations to chunks that were not retrieved are excluded from the source check.

## Layout

```
src/chunking/chunking.py     front matter + one chunk per heading section, chunk ids
src/embedding/embedding.py   text-embedding-3-small (1536 dims)
src/vector_store/store.py    Qdrant local collection md_calc_specs
src/retrieval/               BM25 (rank_bm25) and RRF fusion with dense search; multi_query.py = RAG-Fusion (eval only)
src/generation/              system prompt, context formatting, gpt-4o-mini call
src/answer.py                answer(question, k=3): retrieval + generation, one call
mp2_rag.py                   terminal entry point: --ingest, ask questions, --validate
src/ingest.py                load_chunks() (used by mp2_rag.py --ingest) and a standalone ingest script
evals/validate.py            validation harness
evals/retrieval_eval.py      retrieval metrics
evals/run_store.py           SQLite store of eval runs (evals/eval_runs.db)
dashboard/                   local eval dashboard: server.py (stdlib) + index.html, app.js, style.css
evals/generate_answers.py    answer report
evals/golden_set.jsonl       golden questions (live version; see evals/golden_sets/)
evals/query_variants.jsonl   cached paraphrases for --mode fusion (delete a line to regenerate it)
evals/golden_sets/           frozen versions (golden_set_v1 to v3) + CHANGELOG.md
evals/predefined_questions.jsonl  5 extra questions (formula lookups) with answers and sources
tests/                       offline tests
docs/                        the 12 Markdown calculation specs (the corpus)
```
