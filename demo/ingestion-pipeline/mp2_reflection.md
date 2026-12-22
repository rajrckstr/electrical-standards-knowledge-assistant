# Reflection: building the MV calc-spec RAG pipeline

## How the work progressed

Each step followed the same loop: decide the design, implement it, measure it against the golden set, then decide the next change from the evidence. One change per eval run, so a metric movement could be traced to its cause.

| # | Step | Decision | Evidence that drove it |
|---|---|---|---|
| 1 | Scope | Markdown only; table PDFs parked | pdfplumber merged whole table columns into single cells and dropped blank cells, so rows could not be rebuilt reliably |
| 2 | Chunking | Started with recursive chunking, switched to structure-aware: one chunk per heading section, heading path prepended, front matter stored as metadata | Size-based splitting merged or cut sections; size cannot create section boundaries |
| 3 | IDs | Content-hash `chunk_id`, UUIDv5 point ids in Qdrant | Re-running ingestion overwrites instead of duplicating (86 new, then 86 overwritten) |
| 4 | Golden set | 20 questions; added `section_id` labels and corrected several by reading the chunks | File-level labels could not tell which section answered a question |
| 5 | Dense baseline | Section Hit@1 0.85, Hit@3 1.00, Recall@3 0.93 | Misses at rank 1: GS-001, GS-015, GS-019, where the document intro chunk ranked first |
| 6 | Hybrid search | Dense + BM25 (`rank_bm25`, chosen so BM25 scores are visible), fused with RRF (k = 60) | Hit@1 0.85 → 0.90; nothing got worse |
| 7 | Metadata filters | Tried a `doc_type` / `source` filter and considered a `standards` filter; dropped both | The filter matched all 86 chunks; the standards field is free text and would have excluded the correct file for GS-008 |
| 8 | Generation | Grounded JSON answers with per-sentence citations, refusal sentence and `missing_information` | 20/20 valid JSON, 0 citations outside the context, expected section cited 20/20 |
| 9 | Context size | Top 5 → top 3 chunks | Hit@3 = Hit@5 and Recall@3 = Recall@5; input tokens −21%; no automatic check got worse |
| 10 | Validation | Harness for review: cited source + expected facts per question | Source-match 20/20; facts 50/66 |
| 11 | Reranking | Tried a cross-encoder (`ms-marco-MiniLM-L-6-v2`) on the hybrid top 20; removed it | Recall@3 0.95 → 0.90; on both hard questions the second expected section fell from rank 2 to rank 8 |
| 12 | RAG-Fusion (multi-query) | Tried the question plus 3 paraphrases, hybrid search for each, fused with RRF; not adopted, kept as an eval-only experiment | Hit@1 0.90 → 0.95 but Recall@3 0.94 → 0.92 (golden set v3); the hard question GS-021 did not move |

## What worked

- **Structure-aware chunking.** One chunk per section kept formulas, symbol lists and their explanations together. Every golden section exists as exactly one chunk, which made section-level evaluation possible.
- **Measuring before changing.** The golden set with section labels turned "retrieval seems fine" into numbers per question, and made it possible to see which single item a change affected.
- **Dense retrieval was already strong.** Hit@3 was 1.00 from the first run. On this golden set, hybrid search improved only one question.
- **Choosing hybrid on expected user behaviour.** The golden questions are written in plain engineering language, which suits dense search. Users of this assistant may type exact code identifiers and formula symbols (`Ik3max`, `NS_SCPowerMax`, `I²t`), which is what BM25 matches. Hybrid costs nothing on the golden set and covers that case.
- **The grounding prompt.** Citations per sentence, an exact refusal sentence and a separate `missing_information` field made answers checkable without an LLM: GS-018, whose value is not in the corpus, correctly reported what was missing instead of inventing a number.
- **Readable reports.** Moving eval output from plain text to Markdown tables with each chunk's dense, BM25 and fused rank made it possible to explain *why* a chunk moved, not just that it did.

## What did not work

- **Rewording a question to fix ranking.** Adding "magnitude" to GS-001 did not move NSI-01 above the intro chunk. Embeddings measure similarity of the whole chunk to the question, not whether the chunk contains the answer. Rewording golden questions to fit chunks would also have been overfitting the eval.
- **Hybrid did not fix the intro-first misses.** For GS-001, dense ranked intro 1 / NSI-01 2 and BM25 ranked them 2 / 3. RRF can only reorder chunks when the two lists disagree; here they agreed.
- **The original GS-019.** It needed four sections from three files in one multi-part question. A single blended query vector retrieved only file 06. I replaced the question rather than solving multi-hop retrieval.
- **Metadata filters.** With one document type and every file listed, the filter removed nothing. The `standards` field lists standards cited in the sources, per document, as free text (`IEC 60502-2 Annex B (Tables B.2–B.23)`), so an exact-match filter on `IEC 60502-2` excluded the one file actually about it.
- **Cross-encoder reranking.** I reranked the hybrid top 20 with `cross-encoder/ms-marco-MiniLM-L-6-v2` and removed it from the pipeline, because it does not support the hard questions and makes them worse. Section Hit@1 stayed at 0.90, Recall@3 and Recall@5 dropped from 0.95 to 0.90, and file Recall@1 dropped from 1.00 to 0.90. Only GS-015 improved (LF-03 moved from rank 2 to rank 1). On the two hard questions, which each need two sections, the reranker kept the first section but pushed the second one from rank 2 to rank 8 (CAR-06 for GS-019, CSI-02 for GS-020), so with top 3 sent to the LLM half the evidence was lost. A cross-encoder scores each chunk alone against the question, so it cannot keep two sections that are only useful together, and this model was trained on web search passages, not formulas and code identifiers. It also did not fix the intro-first problem: for GS-001 it moved the short-circuit intro to rank 1, a chunk from the wrong file. Reranking all 86 chunks gave the same results as reranking the top 20.
- **RAG-Fusion (multi-query).** On golden set v3 (21 questions) I ran each question plus 3 gpt-4o-mini paraphrases (temperature 0, cached) through hybrid search and fused the four rankings with RRF, and compared it with plain hybrid on the same set. Section Hit@1 rose from 0.90 to 0.95 (19 → 20 of 21): GS-015 improved (LF-03 from rank 2 to 1) and on GS-021 SCC-06 moved to rank 1 while SCC-01 dropped from 1 to 2. Recall@3 fell from 0.94 to 0.92, because GS-017's TW-08 moved from rank 2 to rank 5, out of the top 3, and GS-020's CSI-02 slipped from 2 to 3. Precision@3 went from 0.41 to 0.40 and file Precision@3 from 0.86 to 0.89. The question I hoped it would help, GS-021, did not improve where it matters: NSI-01 stayed at rank 12 and CAR-02 at rank 33 under every paraphrase, because the paraphrases reuse the same technical words, so each query retrieves the same chunks. GS-001 did not move either (all four queries rank the intro chunk first). It costs four searches instead of one, plus one paraphrase call per new question (cached afterwards). I decided it is not worth it for my requirement, so `answer()` and `mp2_rag.py` still use plain hybrid; the `--mode fusion` experiment and its runs (#8 and #9) stay in the dashboard as a recorded observation.
- **Exact-substring fact matching.** 50/66 understates answer quality: `Eq. (10)` vs "Eq. 10" and `multicore` vs "multi-core" count as misses. A few misses are real omissions (GS-001 leaves out `Zq,min` / `Zq,max`).

## What I would change

- **Test the hybrid claim.** Add identifier-style questions (written the way an engineer would ask, not copied from the corpus) so the reason for choosing hybrid is measured, not assumed.
- **Clean metadata at chunk time.** Store canonical standard IDs per section, taken from the section text, before trying any filter.
- **Tokenizer.** Split camel-case identifiers (`DefaultValues` currently becomes one token, so "default" never matches) and consider light stemming (`factor` ≠ `factors`).
- **Fact matching.** Normalize brackets, hyphens and spacing, or replace substring checks with the LLM judge.
- **Multi-part questions.** Try query decomposition (one retrieval per sub-question) instead of avoiding them in the golden set.
- **Write the golden set with sections from the start**, and avoid copying corpus sentences into questions, which makes every retriever look good.

## One surprise

**The intro chunk kept winning, even when it does not contain the answer.** For GS-001 (default cmax and cmin), NSI-01 holds the values 1.10 and 1.0, but the document intro ranked first in dense search, in BM25, and therefore in hybrid. The intro repeats the question's vocabulary in a short text; BM25 scores the same seven matched words higher in a 67-token chunk than in NSI-01's 124 tokens. Neither retriever can reward "contains the answer", because the answer values are not in the question. The generation step still answered correctly, because NSI-01 was in the top 3, which is a good argument for passing several chunks rather than one.

## Final state

| Measure | Result |
|---|---|
| Retrieval (hybrid, section level) | Hit@1 0.90 · Recall@3 0.95 |
| Answers | 20/20 valid JSON · 0 citations outside context · expected section cited 20/20 |
| Validation harness | Source-match 20/20 · facts 50/66 (substring) |
| Input tokens per golden run | about 31k (top 3) |
| Tests | 58 passing, offline |
