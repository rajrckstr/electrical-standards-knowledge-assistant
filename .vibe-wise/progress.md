# Learning Progress

## Pending decision
- Judge rubric design deferred by learner.
- Deferred by learner (2026-12-14): retry guard for proxy JSONDecodeError in generate_answer. Validation run stopped at GS-019 when the Vocareum proxy returned a corrupted 200 body; the SDK max_retries does not cover this. Same prompt resent 3x was fine. Workaround: re-run the cell.
- Earlier (closed): identifier eval set considered, not built; hybrid kept on reasoning.
- AI correction: Ik3max/IK3Max appears in files 06 (SCC-01, SCC-07) and 11 — not 05/12 as AI said earlier.
- Baseline report (old GS-019 label): demo/ingestion-pipeline/evals/results/retrieval_20261211_192830.txt.
- Deferred: item 18 wording / exact-phrase brittleness (items 11, 18) until generation-judge step; 04 front matter YAML splits "Eq. 10, 11, 15, 16" (learner's data; not edited); learner's print(chunks) in src/ingest.py left as is.
- Parked by learner choice (2026-12-06): table PDF path. Its open questions: cross-table selection + where parsed tables live for lookup(); method_of_installation filter vs row-per-size chunks; rebuilding rows from pdfplumber column-joined cells; missing-cell alignment; per-row material sections; title from page text; per-table config cost. Plan doc: ~/Downloads/rag_table_chunking_explorer.html.
- Also still open: idempotency gaps; generation step of query path.
- Golden set (2026-12-09): learner specified fields question, ideal_answer, source, must_include, must_not_include, difficulty; 20 items, 70/20/10 easy/medium/hard with edge cases, md corpus only, JSONL. AI wrote demo/ingestion-pipeline/evals/golden_set.jsonl (location AI-chosen; source = list of file names only (learner decision 2026-12-10; section ids dropped); id field added at learner request (format GS-001…GS-020, AI-chosen)). Not yet decided: how must_include/must_not_include are scored (substring vs judge); whether source ids drive retrieval metrics.

## Pipeline overview
Introduced:
- AI explained: RAGAS scores query-path output (contexts + answer); some metrics need references, some use LLM judge.
- AI explained: embeddings capture topic not exact values (2.5 vs 25 mm² near-miss risk).
- AI explained: embed + store run at ingest; metadata is stored as payload alongside vector, not embedded, unless written into chunk text.
- AI stated facts: Chroma IDs are strings; Qdrant IDs must be uint or UUID; Chroma rejects None metadata values; older Chroma metadata scalar-only, Qdrant payload supports arrays.
Demonstrated understanding:
- Proposed type-specific chunking (row serialization for tables; structure-aware for md).
- Raised metadata filtering and ingestion idempotency unprompted.
- Query path: embed user query with same model, search store with metadata filter (generation step not yet described).
- Domain reasoning: identified that the example question is ambiguous (loaded conductors missing), correctly cited 36 A (B.52.2) vs 32 A (B.52.4), proposed asking the user a clarifying question with options 2/3.
Needs reinforcement:
- Listed only parse+chunk as ingest-time; embed+store omitted. Generation step omitted from query path.
- Described "embedding the chunks with metadata" (metadata is stored, not embedded).

## Idempotency
Introduced:
- AI explained: chunk-level deterministic IDs (duplicate prevention) vs file-level change detection (skip unchanged docs / avoid re-embedding cost); stale vectors when content changes; add vs upsert semantics.
Demonstrated understanding:
- Learner proposed chunk_id = sha1(source | normalized lowercase whitespace-collapsed text)[:16] — content-derived deterministic ID.
Needs reinforcement:
- Stale-vector cleanup, file-level change detection, Qdrant ID format not yet addressed.

## Evals
Introduced:
- AI explained hit@k, recall@k, MRR, term coverage; file-level golden sources limit hit/recall/MRR to file granularity.
- AI mapped learner metrics to RAGAS: groundedness→faithfulness, answer relevancy→response relevancy, accuracy→factual/answer correctness (needs reference); format = custom rubric.
- AI pointed out all chosen metrics are generation-side; retrieval-side options: context precision/recall or hit rate/recall@k with expected table/row ids.
Demonstrated understanding:
- Learner raised (2026-12-10) that retrieval metrics from the golden set should be computed in the ingestion step, unprompted.
- Learner narrowed scope: not all RAGAS metrics; accuracy, groundedness, format, answer relevancy via LLM-as-judge.

## Table chunking
Introduced:
- AI explained: retrieval-locates + lookup()-reads architecture adds a parsed-table store that must stay in sync with the vector index; changes the LLM's role to phrasing/citing.
- AI showed verified mismatches between plan assumptions and real pdfplumber output (column-joined cells, vanished blanks, material sections, title outside tables).
Demonstrated understanding (from learner's plan document; authorship/reasoning not yet explained in learner's own words):
- Chunk unit: one size row per chunk, each value labelled with full column header path; injected table context (title, material, insulation, temperatures); explicit "not rated" lines.
- Header resolution: drop all-empty columns, then fill merged header cells from left (colspan) / above (rowspan); classify rows (header / diagram / column-number / data).
- Validation gate before indexing: row count, expected sizes, monotonic columns, per-table le_rules, dash pattern.
- Query: regex size parse -> size filter; exact lookup() for value; ambiguous_column handling; parent/child summary chunk option; recall@3 and cells-per-chunk as comparison metrics.
Needs reinforcement:
- Plan built on synthetic B.52.10–13-shaped table; not yet reconciled with B.52.2–5 structure or cross-table selection.

## Markdown chunking
Introduced:
- AI explained: recursive splitter is not section-aware; with sections 48–648 tokens it merges or cuts sections; section_id assignment across boundaries needs a rule; fenced formula blocks can be split.
- AI noted metadata issues: inconsistent key casing, Standards list support in Chroma, doc_type constant for md, source path useful for stale cleanup.
Demonstrated understanding:
- Learner chose to start with a simple baseline (recursive chunking) and measure retrieval before choosing a structure-aware approach.
- Learner selected a compact md metadata set (dropped tags).
- AI explained: recursive splitter tries separators in priority order, re-splits oversize pieces with the next separator, then merges up to size with overlap; separators listed after " " are effectively unused.
- AI explained: LLM judge measures retrieval only if it scores retrieved contexts; alternative is reference-based top-k check with expected section_ids.
- Learner revised separators to drop " " and put "#" earlier (responded to priority-order explanation).
- AI explained: golden `source` section ids enable LLM-free top-k retrieval check; judge should produce separate retrieval and generation scores.
- AI explained: merge step packs pieces to target regardless of section; size cannot create section boundaries.
- AI explained spanning-chunk labeling with a concrete NSI-01/NSI-02 example and three rules.
- Learner asked for options on frontmatter, section_id, prepend, size; reviewed AI proposals grounded in golden-set analysis and confirmed the design (Design checkpoint, 2026-12-10). Confirmation = readiness, not demonstrated understanding of each addition.
- Learner wrote a working heading-path structure-aware chunker (tracks heading levels, resets deeper levels on new heading).
Needs reinforcement:
- Spanning rule concept (learner reported confusion); resolved by switching to section-bounded chunks.
- Expected larger size to fix section separation (size vs boundary rule).
- Separator ordering semantics; section_id source (it is in the ## heading); spanning-chunk metadata rule; retrieval vs answer evaluation.

## Golden set
Implemented (2026-12-11, AI edited at learner's request): section_id list added to all 20 items; learner decisions: item 9 TW-02, 10 TW-03, 11 RLY-01, 19 CAR-01 (not CAR-02); sources trimmed (item 2 -> 01 only; 19 -> 01,03,06; 20 -> 04 only). Validated: all ids exist, files consistent.
Demonstrated understanding:
- Learner changed GS-019 CAR-01 -> CAR-02 based on which section's text answers the question (2026-12-11).
- Learner reviewed the draft and made judgment calls on ambiguous mappings (definitions over worked examples; removed unsupported cited files).
- Learner recognized file-level sources are insufficient for multi-file/multi-section items and proposed a separate section field in the golden set.
Introduced:
- AI analysis (2026-12-10): golden sources changed to file names only (section ids removed); 10/20 items depend on sections >1000 chars; 5/20 need 2+ sections (item 19 needs 4 sections across 3 files -> top_k >= 4); item 18 uses 09 intro; must_include "P = 1" (item 11) and "does not provide" (item 18) not found verbatim in cited files.

## Idempotency and updates (Qdrant)
Introduced:
- AI explained: metadata is created at chunk time and written with the vector; content-hash IDs + upsert revive unchanged tombstoned chunks and leave edited ones tombstoned; tombstone-then-ingest ordering risk on partial failure; Qdrant is_empty/is_null filter; Qdrant point IDs must be uint or UUID.
Demonstrated understanding:
- Learner proposed soft-delete (tombstone with deleted_at) + per-document re-ingest + query-time filtering, unprompted.
- Learner: embed each chunk once.
- AI explained Qdrant point ID types and deterministic conversion options; Qdrant local mode (single-process folder lock, exact search, dev use).
Needs reinforcement:
- Ordering stated as embed -> then enrich with metadata (metadata exists at chunk time).
- Qdrant point ID requirement (learner asked for explanation).

## Retrieval baseline (implemented 2026-12-11)
Demonstrated understanding:
- Learner linked question generality to intro-chunk ranking (partly supported by evidence).
- AI explained: embedding similarity reflects whole-chunk meaning, not answer containment.
- AI explained: a multi-part question embeds to one blended vector dominated by its main topic; same-topic chunks crowd top-k; sub-fact chunks about other topics score low.
Needs reinforcement:
- Explaining causes rather than restating outcomes (Q2 answer).
- Distinguishing "chunk contains the answer" from "chunk is semantically similar to the question" (learner hypothesized query-wording fix; experiment did not support it).
- Results (evals/results/retrieval_20261211_192830.txt): section Hit@1/3/5 = 0.85/1.00/1.00, Recall@1/3/5 = 0.75/0.93/0.93; file Hit = 1.00, Recall = 0.97. Misses at k=1: GS-001, GS-015, GS-019 (intro chunk ranked first). Incomplete at k=5: GS-017 (RLY-04), GS-018 (MV-CS-intro), GS-019 (NSI-01, CAR-01; only file 06 retrieved).

## Hybrid search (implemented 2026-12-12)
Learner decisions: re-run dense baseline first; hybrid with RRF; rank_bm25 instead of fastembed (to see BM25 scores); per-chunk ranks in eval. Approved Implementation checkpoint (AI-proposed: BM25Okapi defaults, tokenizer, k=60, depth 20, src/retrieval/, --mode flag, offline tests).
Introduced:
- AI corrected earlier fact: Qdrant RRF default k = 2 (1/(rank+k-1)); k controls how much rank 1 dominates.
- AI explained: rank_bm25 is in-memory (no sparse vectors in Qdrant), client-side fusion; tokenizer decides matches ("R/X ratio" -> r, x, ratio does not match rxratiosccmax).
- AI feedback on risk prediction: GS-019 could only worsen by losing SCC-01/SCC-06; easy Hit@1 items were the other exposure.
Demonstrated understanding:
- Learner decided (2026-12-12): keep hybrid (dense + BM25), reasoning from expected user behaviour (users may type exact code identifiers and formula symbols) rather than golden-set metrics alone. Not yet verified by eval (no identifier-style golden items).
- Learner asked how the BM25 tokenizer behaves before deciding (AI explained steps, identifier/decimal/prime splitting, no stemming, IDF/TF/length).
- Learner predicted GS-019 risk from multi-source, multi-part question (mechanism partly stated).
- Learner chose rank_bm25 to make BM25 scores inspectable (values transparency for analysis).
Results: dense re-run evals/results/retrieval_20261212_180518.txt (same as baseline); hybrid evals/results/retrieval_hybrid_20261212_181315.txt: section Hit@1 0.85->0.90, Recall@1 0.75->0.76, Hit/Recall@3,5 unchanged; file Recall@5 0.97->0.98. Only GS-019 changed (SCC-01 now rank 1; MV-NSI-intro enters top 5 via BM25 rank 1; NSI-01 fused 12 (d35, s6); CAR-02 fused 33 (d39, s20)). GS-001 and GS-015 still intro-first (intro and target near-tied in both lists). Nothing got worse.

## Eval report format (implemented 2026-12-12)
Learner found the plain-text report unreadable; approved Markdown reports (AI-proposed: .md + JSON sidecar, terminal shows summary only, --compare <report> for change columns, dense mode also shows real rank of missed expected sections). Current pair: evals/results/retrieval_20261212_181733.{md,json} (dense) and retrieval_hybrid_20261212_181737.{md,json} (hybrid, compared vs dense).

## Walkthrough notebook (implemented 2026-12-12)
Learner requested a notebook to run each step and inspect outputs; approved AI proposal: demo/ingestion-pipeline/pipeline_walkthrough.ipynb (setup, parse, chunk, embed, store with RUN_INGEST flag, stored point/UUIDv5, BM25 per-token IDF breakdown, dense/BM25/hybrid side by side with d/s/h ranks, golden eval summary + rendered overview + one question, close). ipykernel 7.4.0 installed in root .venv. retrieval_eval.py refactored: load_golden(), rank_questions() shared by CLI and notebook. Verified: all cells executed in a kernel without errors; 21 tests pass.

## Metadata filter in search (learner-written, reviewed 2026-12-13)
Learner added to store.search(): Filter(must=[doc_type == "calc_spec", source MatchAny hardcoded CORPUS_SOURCES (12 files)]). Learner's print(chunks) etc. in ingest.py: keep (debugging, learner decision).
AI review (verified on a copy of qdrant_data): filter currently a no-op (all 86 chunks match; identical results/order); applies to dense only — BM25 (scroll_all) unfiltered, so hybrid would mix filtered dense with unfiltered BM25 if the filter ever excluded something (simulated: dense 79 vs BM25 86); hardcoded list drifts when files added; fixed inside search() so no per-query filters; unused import qdrant_client.http.models. Asked learner: what is the filter for (always-on scope vs per-question narrowing), and where it should apply.
Demonstrated understanding: learner implemented a Qdrant payload filter (FieldCondition, MatchValue, MatchAny, Filter(must)) unprompted.
Outcome (2026-12-13): learner dropped the standards filter for now (field must be normalized first) and asked to remove the filter from search. AI removed the doc_type/source filter, CORPUS_SOURCES, unused imports, and the learner's in-progress scroll_all filter (filter=qmodels.MatchAny() — invalid: scroll takes scroll_filter, MatchAny requires any=). Verified: 21 tests pass; hybrid runs on a copy of qdrant_data (86/86/86).

## Answer generation (implemented 2026-12-13)
Learner decisions: top 5 chunks; context = text + section_id + source; learner's STRUCTURED_COT_PROMPT; new LLM call; replace GS-019. Approved AI additions: single header [chunk_id | section_id | source]; corpus examples (NSI-03, VD-01/02, out-of-scope refusal) + "format only" line; gpt-4o-mini temp 0 JSON mode, max_retries 3; src/generation/{prompt.py,llm.py}; evals/generate_answers.py (answers_<ts>.jsonl + .md, no-LLM checks); 6 offline tests (27 total pass).
GS-019 replaced (AI draft, learner-requested): asymmetrical multi-core spacing s = √(d12 × d23) + R′L = R′(1 + ys + yp); CAR-04, CAR-06; hard.
AI review of learner prompt: header described 3 ways; LV examples not in corpus and not following citation format; examples must avoid golden sections; 5-sentence cap vs GS-017; chunk_id hash copying risk.
Results: retrieval (new GS-019) dense = hybrid: Hit@1 0.90, Recall@5 0.95, file Recall 1.00 (retrieval_20261213_141349 / retrieval_hybrid_20261213_141353). Answers (answers_20261213_141501): 20/20 valid JSON, 0 refusals, 0 citations outside context, 0 example-id copies, expected section cited 20/20, 3 answers list a citation without inline use (GS-001, 006, 020); GS-018 correctly reports missing tabulated value; GS-001 omits the Zq,min/Zq,max usage part of the ideal answer; GS-017 fits 5 sentences with all values.
Top 3 (implemented 2026-12-13, learner decision; reasoning: Hit@3/Recall@3 = Hit@5/Recall@5, token saving): TOP_K = 3 in generate_answers.py (--top-k overrides); report labels use actual k. Run answers_20261213_142654: 20/20 JSON, 0 bad citations, expected cited 20/20, missing_information only GS-018 (same as top 5); input tokens 39,848 -> 31,634 (−21%); 9/20 answers identical, 11 reworded; GS-017 now takes all values from RLY-06 and Wlim from TW-08 (valid: TW-08 contains 452,660,902.829 A²s); GS-014 dropped the intro citation.

## Validation harness (implemented 2026-12-13)
Learner supplied validate_against() for project review; approved AI additions: evals/validate.py (learner's printing kept; expected_source -> source[0], expected_facts -> must_include fallbacks; CLI path arg, default golden set); src/answer.py answer(question, k=3) (hybrid top-k + LLM, citations resolved to {chunk_id, section_id, source}, invalid citations separated, end-to-end latency_ms, shared Qdrant client + BM25 index closed at exit); tests/test_answer.py (5 offline tests with fakes; 32 total pass).
Run: Source-match 20/20; facts 50/66 (substring; GS-018 0/3 and GS-020 0/5 mostly wording, GS-001 2/4 real omission); latency 2.9–7.1 s per question. Exact-phrase brittleness now visible to reviewer; normalization not decided.
Notebook updated (2026-12-13, approved): kept learner edits (cell 6 commented print, cell 17 import json + print payloads); TOP = 3; new steps 8 prompt + context (tokens, exact user message), 9 one generate_answer() call + no-LLM checks, 10 answer() end to end via notebook client (retriever param), 11 validation harness (closes notebook client; RUN_VALIDATION flag), 12 close both clients. Verified: all 37 cells executed in a kernel; saved without outputs. Backup of learner version: scratchpad notebook_backup.ipynb.

README (2026-12-13): demo/ingestion-pipeline/README.md written for the project reviewer (setup, run commands, question file format, current results, notes, layout).
REFLECTION (2026-12-13): demo/ingestion-pipeline/mp2_reflection.md drafted at learner request (worked / did not work / would change / one surprise + progression table). Learner points: dense worked, hybrid chosen for exact-identifier queries (accurate). Learner stated "top 3 to top 5 as both show same RRF" — AI corrected: change was top 5 -> top 3, reason Hit@3/Recall@3 = Hit@5/Recall@5 (RRF values always cluster; not evidence). "Would change" and "surprise" (intro chunk winning GS-001) drafted by AI from recorded findings; learner to confirm they reflect their view.

Env + entry point (2026-12-14): demo/ingestion-pipeline/.env (key copied from root, git-ignored) + .env.example + folder .gitignore (.env, qdrant_data/, caches; evals/results kept tracked). Learner removed the hard-coded Vocareum DEFAULT_BASE_URL: OPENAI_BASE_URL now required in .env. mp2_rag.py (approved): terminal entry point, auto-ingest when empty, single-question + prompt loop, per-question errors don't end the loop, clear Qdrant-lock message. 34 tests pass; verified live (Ik3max -> SCC-01 cited).

Predefined questions + validate (2026-12-14, approved): evals/predefined_questions.jsonl PQ-001..005 (Ik3max SCC-01, proximity yp CAR-05, transformer line current LF-03, skin ys CAR-03, AC resistance CAR-06 +02/03/05); golden-set fields; facts are numbers/code symbols (not Unicode formulas) to limit substring brittleness. Overlap: PQ-003 shares LF-03 with GS-015, PQ-005 shares CAR-06 with GS-019. mp2_rag.py validate(which) + --validate [all|golden|predefined] wraps learner's validate_against (k fixed at 3 there; --k not applied). Live: predefined Source-match 5/5, facts 14/14. 35 tests pass.

Explicit ingest (2026-12-14, approved): mp2_rag.py ingest() + --ingest (embed first, then delete/recreate md_calc_specs; prints chunks per file, points stored); replaces --reingest. Learner chose: no auto-ingest; asking on an empty store exits with "run python mp2_rag.py --ingest". qdrant_data/ deleted at learner request so they can try first-time ingest. Verified ingest twice in a temp folder (86 points, no duplicates). 37 tests pass.

Rerank experiment (2026-12-20, learner's notebook cells 20-23, ms-marco-MiniLM-L-6-v2 on hybrid top 20; not in pipeline): golden section Hit@1 0.90 = hybrid; Recall@1 0.78 -> 0.80; Recall@3/5 0.95 -> 0.90; file Recall@1 1.00 -> 0.90 (GS-001 -> MV-SCC-intro, GS-018 -> TW-08 at rank 1). Better: GS-015 LF-03 2->1. Worse: GS-019 CAR-06 2->8, GS-020 CSI-02 2->8, GS-018 CS-01 1->2, GS-016, GS-017. Reranking all 86 gave identical results. Learner fixed KeyError 'cross' (x loop over candidates); ranks() still reads r['x'] directly. Decision (2026-12-20): learner removed rerank (hurts hard questions); recorded in mp2_reflection.md (progression row 11 + What did not work). Notebook cells removed; backup scratchpad notebook_with_rerank_backup.ipynb.

Precision@k (2026-12-20, approved: section + file, added to retrieval_eval): precision_at_k (relevant chunks in top k / k; file level counts chunks, not distinct files) + precision_ceiling per question (relevant chunks that exist, capped at k, / k), shown as "Precision@k max". Older reports still compare (.get). Hybrid golden run: section P@3 0.38 (max 0.42), P@5 0.23 (max 0.25); file P@3 0.83, P@5 0.82. Off-file chunks in top 3 for 10 questions (one each); GS-017's TW-08 is actually useful (cable check) but its label lists only file 11. Report retrieval_hybrid_20261220_194300.md. 41 tests pass.

Golden set v2 (2026-12-20, approved "snapshot + changelog"): GS-017 + source 10_cable_thermal_withstand.md (after file 11) + section TW-08. evals/golden_sets/golden_set_v1.jsonl (c78b1d3e) + golden_set_v2.jsonl (43487b1b) frozen; CHANGELOG.md; GOLDEN_VERSION="v2" in retrieval_eval; reports record golden_version + golden_sha; --compare warns on mismatch; test fails if live file != frozen copy of GOLDEN_VERSION. AI first said GS-017 Recall would drop: true only @1; @3 rises (TW-08 rank 2) — corrected. v2 hybrid: section R@3 0.96, P@3 0.40 (max 0.43), file P@3 0.85. Report retrieval_hybrid_20261220_201317.md. 43 tests.

Golden set v3 (2026-12-21): learner added GS-021 (hard; Ik3max + peak trace; labels NSI-01, CAR-02, SCC-01, SCC-06; files 01/03/06). AI check: all facts in docs; supporting facts also in NSI-02, CSI-10 (file 04), FIA-03 (file 05), intros 01/06 — learner chose to keep labels as-is (recorded in CHANGELOG). Frozen golden_set_v3.jsonl (f5606c6b), GOLDEN_VERSION v3. Hybrid v3: section Hit@1 0.90, R@3 0.94, P@3 0.41 (max 0.46), file P@3 0.86. GS-021 hybrid: top 5 all file 06 (SCC-01, SCC-06, MV-SCC-intro, SCC-07, MV-NSI-intro); NSI-01 rank 12, CAR-02 rank 33 -> R@3 0.50, file R@3 0.33. Report retrieval_hybrid_20261221_195429.md.
Pending: RAG-Fusion checkpoint (learner: 3 paraphrase variants + original = 4 queries, hybrid per query, watch GS-001/015/017/018/021; repeatability = AI suggested cached variants at temp 0). Learner chose "Discuss" without detail, then added GS-021.

RAG-Fusion (2026-12-21, approved; eval only, answer()/mp2_rag stay hybrid): src/retrieval/multi_query.py (generate_variants 3 paraphrases gpt-4o-mini temp 0 JSON; VariantCache evals/query_variants.jsonl keyed question+model+prompt hash; fuse_query_rankings = RRF k=60 depth 20 over per-query hybrid lists; rag_fusion_search). retrieval_eval --mode fusion + watch list (GS-001/015/017/018/021) in reports + terminal. 48 tests. Results v3 vs hybrid: section Hit@1 0.90->0.95 (GS-015 LF-03 2->1), R@1 0.74->0.79, R@3 0.94->0.92 (GS-017 TW-08 2->5), file P@3 0.86->0.89. GS-001 unchanged (all 4 queries rank intro 1, NSI-01 3). GS-021 NSI-01 12, CAR-02 33 unchanged: paraphrases near-identical wording -> same lists. Cached rerun identical. Reports retrieval_fusion_20261221_200338.md (+ _200358 rerun). Decision keep/drop pending with learner; AI pointed at sub-question decomposition for GS-021-type questions.

Fusion decision (2026-12-21): learner keeps fusion for now ("no need remove"), wants to observe GS-021 more.
Eval dashboard (2026-12-21, approved; learner chose plain HTML + stdlib server, SQLite, import-then-delete old reports, retrieval-only Run button): evals/run_store.py (evals/eval_runs.db; save/list/get/delete/import, runs ordered by run_at), retrieval_eval saves each run to DB (+ --note, --report, --compare <run id>), dashboard/server.py (127.0.0.1:8765, Host check, JSON API, subprocess runner with lock hint), dashboard/index.html+app.js+style.css (switchgear palette RAL 7035; A brown / B blue; meters with best-possible tick; watch grid; drill-down; runs table with A/B + delete). Imported 9 retrieval reports as runs #1-#9 and deleted their .json/.md; kept answers_* and 3 old .txt. 53 tests. Verified API, lock hint (notebook kernel held lock), and save path (check run #10 then deleted). Not visually checked in a browser by AI.
Dashboard redesign (2026-12-21): learner said first version was hard to read. AI screenshotted it (headless Chrome): default compared two identical fusion reruns, 6 bars x 3 k values, abstract 0.xx values, old golden sets mixed in. Learner chose: plain-word scoreboard (latest run per technique on current golden set; "19 of 21", percentages, best marked, explanations), "what moved" compare (expected sections Better/Worse with rank a -> b in words), current golden set only by default (toggle for older). Default compare = newest run vs newest run of another technique; after a dashboard run = new run vs previous run of the same technique. Everything at top 3 (pipeline k). 53 tests.

## Experiment journal dashboard (2026-12-22, approved)
Learner asked to use ui-ux-pro-max and show "all metrics as per my observations on my golden sets". ui-ux-pro-max design system: app shell (tabs + KPI strip + table + detail panel), Swiss/minimal, primary #1E40AF on #F8FAFC, Fira Sans/Code (local only, no CDN). Learner decisions: observation per run stored in DB; tabs per golden set; journal table + detail. Built: run_store observation/verdict columns (auto-migrated), set_observation, save_recorded_run, backfill_golden_versions (--backfill-golden; matched #3-#5 to v1, #1-#2 'before v1'); PATCH /api/runs/<id>; rewritten index.html/app.js/style.css. Rerank added as recorded run #11 (v1, numbers from mp2_reflection.md). Observations/verdicts pre-filled by AI from mp2_reflection.md + CHANGELOG, for the learner to edit. Backup evals/eval_runs.backup_20261222.db. 58 tests. Verified in browser at 1440 and 375 px.

## Dashboard: named metrics + golden set view (2026-12-22)
Learner: Hit rate, Recall, Precision were not visible by name and the golden set needed too much scrolling. Revised the approved journal (AI decided the details; learner can redirect): metric bar (Sections|Files, top 1|3|5) drives the strip and journal columns, with one-line definitions always visible; "Golden set questions" view switch beside the journal (question, text, rank chips for compared run vs selected run, change, filters All/Watch/Changed, click a question for its top chunks); detail panel sticky on wide screens and no longer holds the long question list. Front end only (no server/schema change). 58 tests.

## RAG-Fusion decision (2026-12-22)
Learner: "fusion is not worth it as per my requirement, so keep it as one of my observations." Same treatment as rerank: runs #8/#9 verdict removed with observation in the dashboard; mp2_reflection.md row 12 + "What did not work" bullet (v3 numbers: Hit@1 0.90 -> 0.95, Recall@3 0.94 -> 0.92, GS-021 NSI-01 12 / CAR-02 33 unchanged); test count 37 -> 58. Code kept (eval-only: multi_query.py, --mode fusion, cached variants) since answer()/mp2_rag never used it; deleting it left as an offer. Run form now defaults to hybrid. GS-021 next idea still open: sub-question decomposition.

## HyDE in the notebook (2026-12-22, approved)
Learner: check HyDE score on GS-001/015/017/021 in pipeline_walkthrough.ipynb for debugging, they run it, then decide about the pipeline. Learner had started hyde_retrieve (cell "#hyde"): stub used the Qdrant `client` for chat and the embedding MODEL as chat model, no temperature, no embed/retrieve step. Design choice (learner picked, AI-recommended): dense side from the embedded hypothetical answer, BM25 from the original question (hybrid_search(client, index, question, hypo_vec)) so only one thing changes vs hybrid. Written: section "7b · HyDE" (markdown + 6 code cells, ids hyde-*) before step 8; the stub moved into it and fixed (_get_client, CHAT_MODEL, temperature 0, per-question cache). Outputs: hypothetical answers, expected-section ranks hybrid vs HyDE, Hit/Recall/Precision @1/3/5 (section level) for the 4 questions, top-3 chunks with RRF + dense rank. Not run (learner runs it). Backup of the notebook before the edit: scratchpad notebook_before_hyde.ipynb. Pipeline unchanged. Open: sub-question decomposition for GS-021; HyDE result decides whether it goes into the pipeline.
