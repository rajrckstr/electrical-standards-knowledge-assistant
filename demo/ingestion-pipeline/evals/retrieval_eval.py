"""Retrieval eval: golden questions -> Qdrant top-k -> Hit@k, Recall@k and Precision@k.

Scored at two levels:
  section level: expected `section_id` values vs retrieved chunks' section_id
  file level:    expected `source` files vs retrieved chunks' source file

Precision@k = relevant chunks in the top k / k. File level counts chunks, so two
chunks from the expected file count twice. Its best possible value is capped by
how many relevant chunks exist: with one expected section, section Precision@3
is at most 0.33. Reports show that ceiling ("max") next to the value.

Modes:
  dense  (default) cosine search in Qdrant
  hybrid           dense + in-memory BM25 (rank_bm25), fused with RRF; each row
                   also shows the chunk's dense and BM25 rank and score
  fusion           RAG-Fusion: the question + 3 LLM paraphrases, hybrid search for each,
                   fused again with RRF. Paraphrases are cached in evals/query_variants.jsonl
                   (generated once at temperature 0, reused on later runs).

Output: every run is saved as one row in evals/eval_runs.db (see evals/run_store.py and the
dashboard: python -m dashboard.server). The terminal shows the summary and the run id.
--report also writes the old files to evals/results/:
  retrieval[_hybrid|_fusion]_<ts>.md    readable report (open in VS Code, Cmd+Shift+V to preview)
  retrieval[_hybrid|_fusion]_<ts>.json  the same run as data

Run from demo/ingestion-pipeline (after src.ingest):
    ../../.venv/bin/python -m evals.retrieval_eval
    ../../.venv/bin/python -m evals.retrieval_eval --mode hybrid --compare evals/results/retrieval_<ts>.md
    ../../.venv/bin/python -m evals.retrieval_eval --mode fusion --compare 12 --note "new paraphrase prompt"
    (--compare takes a run id from the store, or an old report's .md / .json path)
"""

import argparse
import hashlib
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from evals import run_store
from src.embedding.embedding import MODEL, embed_texts
from src.retrieval.bm25 import BM25Index
from src.retrieval.hybrid import FUSION_DEPTH, RRF_K, hybrid_search
from src.retrieval.multi_query import N_VARIANTS, VARIANT_MODEL, VariantCache, prompt_hash, rag_fusion_search
from src.vector_store.store import COLLECTION, count, get_client, scroll_all, search

KS = (1, 3, 5)
LEVELS = ("section", "file")
METRICS = ("hit", "recall", "precision")
DIFFICULTIES = ("easy", "medium", "hard")
EVALS_DIR = Path(__file__).resolve().parent
GOLDEN_PATH = EVALS_DIR / "golden_set.jsonl"
GOLDEN_VERSION = "v3"   # bump with a frozen copy in evals/golden_sets/ and a CHANGELOG.md entry
RESULTS_DIR = EVALS_DIR / "results"
VARIANTS_PATH = EVALS_DIR / "query_variants.jsonl"   # cached paraphrases for --mode fusion
WATCH_IDS = ("GS-001", "GS-015", "GS-017", "GS-018", "GS-021")   # learner's watch list: expected-section ranks per run
MODES = ("dense", "hybrid", "fusion")


# ---------------------------------------------------------------- metrics

def hit_at_k(expected, retrieved, k):
    return 1.0 if set(expected) & set(retrieved[:k]) else 0.0


def recall_at_k(expected, retrieved, k):
    exp = set(expected)
    return len(exp & set(retrieved[:k])) / len(exp) if exp else 0.0


def precision_at_k(expected, retrieved, k):
    """Share of the top k that is relevant; retrieved is one entry per chunk."""
    exp = set(expected)
    return sum(1 for r in retrieved[:k] if r in exp) / k


def precision_ceiling(expected, all_retrieved, k):
    """Best possible Precision@k: relevant chunks that exist (capped at k) / k."""
    exp = set(expected)
    return min(sum(1 for r in all_retrieved if r in exp), k) / k


def dedupe(items):
    """Keep first occurrence order (several chunks can come from one file)."""
    return list(dict.fromkeys(items))


def score_item(item, results):
    """results: [(payload, score), ...] in rank order."""
    sections = [p["section_id"] for p, _ in results]
    chunk_files = [p["source"] for p, _ in results]   # one entry per chunk, for precision
    out = {}
    for k in KS:
        # File level: the top-k *chunks* decide which files were retrieved.
        files_k = dedupe(p["source"] for p, _ in results[:k])
        out[("section", "hit", k)] = hit_at_k(item["section_id"], sections, k)
        out[("section", "recall", k)] = recall_at_k(item["section_id"], sections, k)
        out[("file", "hit", k)] = hit_at_k(item["source"], files_k, len(files_k))
        out[("file", "recall", k)] = recall_at_k(item["source"], files_k, len(files_k))
        out[("section", "precision", k)] = precision_at_k(item["section_id"], sections, k)
        out[("file", "precision", k)] = precision_at_k(item["source"], chunk_files, k)
    return out


def mean(values):
    return sum(values) / len(values) if values else 0.0


# ---------------------------------------------------------------- run record (also the JSON sidecar)

def by_level(scores_list):
    """{level: {metric: [mean@k for k in KS]}} over a list of score_item dicts."""
    return {lv: {m: [mean([s[(lv, m, k)] for s in scores_list]) for k in KS] for m in METRICS} for lv in LEVELS}


def build_record(mode, items, ranked_all, top_k=max(KS), queries=None):
    """ranked_all: per question, every chunk best first as dicts with
    payload, score (cosine or RRF), dense=(rank, cosine), bm25=(rank, score) or None,
    and in fusion mode per_query = the chunk's hybrid rank for each query.
    queries (fusion): per question, the queries used, original first."""
    all_scores, out_items, ceilings = [], [], []
    for n, (item, ranked) in enumerate(zip(items, ranked_all)):
        ceilings.append({
            "section": [precision_ceiling(item["section_id"], [r["payload"]["section_id"] for r in ranked], k) for k in KS],
            "file": [precision_ceiling(item["source"], [r["payload"]["source"] for r in ranked], k) for k in KS],
        })
        top = ranked[:top_k]
        s = score_item(item, [(r["payload"], r["score"]) for r in top])
        all_scores.append(s)
        shown = {r["payload"]["section_id"] for r in top}
        rows = [
            {"rank": i, "section_id": r["payload"]["section_id"], "source": r["payload"]["source"],
             "section_title": r["payload"]["section_title"], "expected": r["payload"]["section_id"] in item["section_id"],
             "score": r["score"], "dense": r["dense"], "bm25": r["bm25"], "per_query": r.get("per_query")}
            for i, r in enumerate(ranked, 1)
        ]
        out_items.append({
            "id": item.get("id", "?"), "difficulty": item.get("difficulty", "?"), "question": item["question"],
            "expected_sections": item["section_id"], "expected_files": item["source"],
            "top": rows[:top_k],
            "missed": [r for r in rows if r["expected"] and r["section_id"] not in shown],
            "scores": by_level([s]),
            "queries": queries[n] if queries else None,
        })
    groups = defaultdict(list)
    for it, s in zip(out_items, all_scores):
        groups[it["difficulty"]].append(s)
    meta = {"mode": mode, "collection": COLLECTION, "model": MODEL, "golden_set": GOLDEN_PATH.name,
            "golden_version": GOLDEN_VERSION, "golden_sha": golden_fingerprint(),
            "questions": len(items), "top_k": top_k, "run_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    if mode in ("hybrid", "fusion"):
        meta.update({"rrf_k": RRF_K, "fusion_depth": FUSION_DEPTH, "bm25": "BM25Okapi (k1=1.5, b=0.75)"})
    if mode == "fusion":
        meta.update({"queries_per_question": N_VARIANTS + 1, "variant_model": VARIANT_MODEL,
                     "variant_prompt_hash": prompt_hash()})
    precision_max = {lv: [mean([c[lv][i] for c in ceilings]) for i in range(len(KS))] for lv in LEVELS}
    return {"meta": meta, "summary": by_level(all_scores), "precision_max": precision_max,
            "difficulty": {d: {"n": len(g), **by_level(g)["section"]} for d, g in groups.items()},
            "items": out_items}


# ---------------------------------------------------------------- formatting

def delta(new, old):
    d = new - old
    return "" if abs(d) < 0.005 else (f" ▲ +{d:.2f}" if d > 0 else f" ▼ {d:.2f}")


def rank_cell(entry, fmt):
    """[rank, score] -> 'rank (score)'; None -> '–' (BM25 score 0: no shared token)."""
    return "–" if entry is None else f"{entry[0]} ({entry[1]:{fmt}})"


def mode_label(meta):
    if meta["mode"] == "fusion":
        return (f"RAG-Fusion — question + {meta['queries_per_question'] - 1} paraphrases, hybrid per query, "
                f"RRF k={meta['rrf_k']}, top {meta['fusion_depth']} per list")
    if meta["mode"] == "hybrid":
        return f"Hybrid — dense + BM25, RRF k={meta['rrf_k']}, top {meta['fusion_depth']} per list"
    return "Dense — cosine similarity"


def run_name(meta):
    return f"{meta['mode']} @ {meta['run_at']}"


def item_change(it, old):
    """Short text of section-level changes vs the baseline item."""
    if old is None:
        return "not in baseline"
    changes = []
    for metric, idx, label in (("hit", 0, "Hit@1"), ("recall", 0, "R@1"), ("recall", 2, "R@5")):
        a, b = old["scores"]["section"][metric][idx], it["scores"]["section"][metric][idx]
        if abs(a - b) >= 0.005:
            changes.append(f"{label} {a:.2f}→{b:.2f}")
    if old["top"][0]["section_id"] != it["top"][0]["section_id"]:
        changes.append(f"top-1 {old['top'][0]['section_id']}→{it['top'][0]['section_id']}")
    return "; ".join(changes) or "—"


def format_markdown(rec, base=None):
    meta = rec["meta"]
    fusion = meta["mode"] == "fusion"
    hybrid = meta["mode"] in ("hybrid", "fusion")
    w = [f"# Retrieval eval — {mode_label(meta)}", ""]
    w.append(f"Run {meta['run_at']} · collection `{meta['collection']}` · model `{meta['model']}` · "
             f"golden set `{meta['golden_set']}` {meta.get('golden_version', '')} (`{meta.get('golden_sha', '?')}`, {meta['questions']} questions) · top {meta['top_k']} per question")
    if base:
        w.append(f"\nCompared with baseline: **{mode_label(base['meta'])}** ({base['meta']['run_at']}). ▲▼ = change vs baseline.")
        warning = golden_mismatch(meta, base['meta'])
        if warning:
            w.append(f"\n> ⚠ {warning}")

    w += ["", "## Summary", "", "| Level | Metric | " + " | ".join(f"k={k}" for k in KS) + " |", "|---|---|" + "---:|" * len(KS)]
    for lv in LEVELS:
        for m in METRICS:
            vals = rec["summary"][lv][m]
            old = base["summary"][lv].get(m) if base else None   # older reports have no precision
            cells = [f"{v:.2f}" + (delta(v, old[i]) if old else "") for i, v in enumerate(vals)]
            w.append(f"| {lv.capitalize()} | {m.capitalize()}@k | " + " | ".join(cells) + " |")
        if "precision_max" in rec:
            w.append(f"| {lv.capitalize()} | *Precision@k max* | " + " | ".join(f"*{v:.2f}*" for v in rec["precision_max"][lv]) + " |")
    w += ["", "*Precision@k max* = best possible Precision@k on this golden set (relevant chunks that exist, capped at k, / k)."]

    w += ["", "### By difficulty (section level)", "",
          "| Difficulty | n | " + " | ".join(f"{m.capitalize()}@{k}" for m in METRICS for k in KS) + " |",
          "|---|---:|" + "---:|" * (len(METRICS) * len(KS))]
    for d in DIFFICULTIES:
        g = rec["difficulty"].get(d)
        if g:
            old = base["difficulty"].get(d) if base else None
            cells = [f"{v:.2f}" + (delta(v, old[m][i]) if old and m in old else "") for m in METRICS for i, v in enumerate(g[m])]
            w.append(f"| {d} | {g['n']} | " + " | ".join(cells) + " |")

    w += ["", "## Watch list", "", "Rank of each expected section (out of all chunks)"
          + (f" in the baseline ({base['meta']['mode']}) and in this run." if base else " in this run."), "",
          "| ID | Expected section | " + ("Baseline rank | " if base else "") + "Rank | " + ("Change |" if base else ""),
          "|---|---|" + ("---:|" if base else "") + "---:|" + ("---|" if base else "")]
    for row in watch_rows(rec, base):
        cells = [row["id"], row["section"]] + ([str(row["base_rank"] or "–")] if base else []) + [str(row["rank"])]
        if base:
            cells.append(row["change"])
        w.append("| " + " | ".join(cells) + " |")

    old_items = {it["id"]: it for it in base["items"]} if base else {}
    w += ["", "## Overview", "", "Section level. ✓ = expected section. Click an ID to jump to its details.", "",
          "| ID | Difficulty | Top-1 | Hit@1 | Recall@5 | Expected | Missing from top 5 |" + (" Change vs baseline |" if base else ""),
          "|---|---|---|:---:|---:|---|---|" + ("---|" if base else "")]
    for it in rec["items"]:
        top1 = it["top"][0]
        sec = it["scores"]["section"]
        missing = ", ".join(r["section_id"] for r in it["missed"]) or "—"
        row = (f"| [{it['id']}](#{it['id'].lower()}) | {it['difficulty']} | {top1['section_id']}{' ✓' if top1['expected'] else ''} | "
               f"{'✅' if sec['hit'][0] else '❌'} | {sec['recall'][-1]:.2f} | {', '.join(it['expected_sections'])} | {missing} |")
        if base:
            row += f" {item_change(it, old_items.get(it['id']))} |"
        w.append(row)

    w += ["", "## Per question", ""]
    if fusion:
        w += ["Columns: **RRF** fused across queries · **Hybrid rank per query** (Q1 = original question, Q2–Q4 = paraphrases; "
              "`–` = outside that query's ranking) · **Dense** and **BM25** rank for Q1. "
              "✗ rows = expected sections outside the top 5, at their real fused rank.", ""]
    elif hybrid:
        w += ["Columns: **RRF** fused score · **Dense** rank (cosine) · **BM25** rank (score), `–` = BM25 score 0. "
              "Ranks are out of all chunks. ✗ rows = expected sections outside the top 5, at their real fused rank.", ""]
    else:
        w += ["✗ rows = expected sections outside the top 5, at their real dense rank (out of all chunks).", ""]
    for it in rec["items"]:
        w += [f"### {it['id']}", "",
              f"**{it['difficulty']}** · expected: **{', '.join(it['expected_sections'])}** · files: {', '.join(it['expected_files'])}",
              "", f"> {it['question']}", ""]
        if fusion and it.get("queries"):
            w += ["Queries:", ""] + [f"{i}. {q}" for i, q in enumerate(it["queries"], 1)] + [""]
        if fusion:
            w += ["| # | | Section | RRF | Hybrid rank per query | Dense (Q1) | BM25 (Q1) | File | Title |",
                  "|---:|:---:|---|---:|---|---:|---:|---|---|"]
        elif hybrid:
            w += ["| # | | Section | RRF | Dense | BM25 | File | Title |", "|---:|:---:|---|---:|---:|---:|---|---|"]
        else:
            w += ["| # | | Section | Cosine | File | Title |", "|---:|:---:|---|---:|---|---|"]
        for r in it["top"] + it["missed"]:
            missed = r in it["missed"]
            mark = "✗" if missed else ("✓" if r["expected"] else "")
            sid = f"**{r['section_id']}**" if r["expected"] else r["section_id"]
            if missed:
                sid += " *(missed)*"
            if fusion:
                per_q = " / ".join(str(x) if x else "–" for x in (r.get("per_query") or []))
                w.append(f"| {r['rank']} | {mark} | {sid} | {r['score']:.4f} | {per_q} | {rank_cell(r['dense'], '.3f')} | "
                         f"{rank_cell(r['bm25'], '.2f')} | {r['source']} | {r['section_title']} |")
            elif hybrid:
                w.append(f"| {r['rank']} | {mark} | {sid} | {r['score']:.4f} | {rank_cell(r['dense'], '.3f')} | "
                         f"{rank_cell(r['bm25'], '.2f')} | {r['source']} | {r['section_title']} |")
            else:
                w.append(f"| {r['rank']} | {mark} | {sid} | {r['score']:.3f} | {r['source']} | {r['section_title']} |")
        w += ["", "| | " + " | ".join(f"Hit@{k} | Recall@{k} | Precision@{k}" for k in KS) + " |", "|---|" + "---:|" * (3 * len(KS))]
        for lv in LEVELS:
            sc = it["scores"][lv]
            w.append(f"| {lv.capitalize()} | " + " | ".join(f"{sc['hit'][i]:.0f} | {sc['recall'][i]:.2f} | {sc['precision'][i]:.2f}" for i in range(len(KS))) + " |")
        w.append("")
    return "\n".join(w) + "\n"


def format_terminal_summary(rec, base=None):
    meta = rec['meta']
    w = [f"Retrieval eval  |  {mode_label(meta)}  |  {meta['questions']} questions  |  golden set {meta.get('golden_version', '?')} ({meta.get('golden_sha', '?')})"]
    if base:
        w.append(f"Baseline: {run_name(base['meta'])}")
        warning = golden_mismatch(meta, base['meta'])
        if warning:
            w.append(f"⚠ {warning}")
    w.append(f"  {'':24}" + "".join(f"{'k=' + str(k):>15}" for k in KS))
    for lv in LEVELS:
        for m in METRICS:
            vals = rec["summary"][lv][m]
            old = base["summary"][lv].get(m) if base else None   # older reports have no precision
            cells = "".join(f"{f'{v:.2f}' + (delta(v, old[i]) if old else ''):>15}" for i, v in enumerate(vals))
            w.append(f"  {lv.capitalize() + ' ' + m.capitalize() + '@k':24}{cells}")
        if "precision_max" in rec:
            w.append(f"  {lv.capitalize() + ' Precision@k max':24}" + "".join(f"{v:>15.2f}" for v in rec["precision_max"][lv]))
    rows = watch_rows(rec, base)
    if rows:
        w.append("\nWatch list: expected-section rank" + (f" ({base['meta']['mode']} -> {rec['meta']['mode']})" if base else ""))
        for row in rows:
            ranks = f"{row['base_rank'] or '–'} -> {row['rank']}" if base else str(row["rank"])
            w.append(f"  {row['id']}  {row['section']:<14}{ranks:>10}   {row['change'] if base else ''}")
    return "\n".join(w)


def expected_ranks(it):
    """{section_id: rank} for an item's expected sections (from its top rows and missed rows)."""
    return {r["section_id"]: r["rank"] for r in it["top"] + it["missed"] if r["expected"]}


def watch_rows(rec, base=None, ids=WATCH_IDS):
    """Rank of each expected section for the watch-list questions, with the baseline rank if given."""
    old = {it["id"]: it for it in base["items"]} if base else {}
    rows = []
    for it in rec["items"]:
        if it["id"] not in ids:
            continue
        now, before = expected_ranks(it), expected_ranks(old[it["id"]]) if it["id"] in old else {}
        for sec in it["expected_sections"]:
            a, b = before.get(sec), now.get(sec)
            change = "—" if a is None or a == b else ("▲ better" if b < a else "▼ worse")
            rows.append({"id": it["id"], "section": sec, "base_rank": a, "rank": b, "change": change})
    return rows


def load_baseline(path):
    """Accepts a run id from the store, or a report's .md or .json path (reads the .json sidecar)."""
    if str(path).lstrip("#").isdigit():
        rec = run_store.get_run(int(str(path).lstrip("#")))
        if rec is None:
            raise SystemExit(f"No run #{path} in {run_store.DB_PATH.name} (python -m evals.run_store --list).")
        return rec
    sidecar = Path(path).with_suffix(".json")
    if not sidecar.exists():
        raise SystemExit(f"No JSON sidecar at {sidecar} (only reports from this version can be compared).")
    return json.loads(sidecar.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- run

def golden_fingerprint(path=GOLDEN_PATH):
    """First 8 hex characters of the file's SHA-256: changes whenever any label changes."""
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:8]


def golden_mismatch(meta, base_meta):
    """Warning text when a baseline was run on a different golden set, else None."""
    if "golden_sha" not in base_meta:
        return ("Baseline has no golden-set version (run before versioning, so v1 or older). "
                "Score changes may come from label changes, not retrieval.")
    if base_meta["golden_sha"] != meta.get("golden_sha"):
        return (f"Golden set changed since baseline ({base_meta.get('golden_version', '?')} → "
                f"{meta.get('golden_version', '?')}, see evals/golden_sets/CHANGELOG.md). "
                "Score changes may come from label changes, not retrieval.")
    return None


def load_golden(path=GOLDEN_PATH):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def rank_questions(client, mode, items, vectors, index=None, queries=None):
    """Per question, every chunk best first (dicts with payload, score, dense, bm25).

    Dense mode ranks all chunks too, so missed expected sections show their real rank.
    Fusion mode: queries[i] are question i's queries (original first) and vectors[i] their vectors.
    """
    if mode == "fusion":
        index = index or BM25Index(scroll_all(client))
        return [
            [{**r, "score": r["rrf"]} for r in rag_fusion_search(client, index, qs, vs)]
            for qs, vs in zip(queries, vectors)
        ]
    if mode == "hybrid":
        index = index or BM25Index(scroll_all(client))
        return [
            [{**r, "score": r["rrf"]} for r in hybrid_search(client, index, it["question"], v)]
            for it, v in zip(items, vectors)
        ]
    n = count(client)
    return [
        [{"payload": p, "score": s, "dense": (i, s), "bm25": None} for i, (p, s) in enumerate(search(client, v, n), 1)]
        for v in vectors
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=MODES, default="dense")
    parser.add_argument("--compare", metavar="RUN", help="run id from the store (or an old report .md/.json) to show changes against")
    parser.add_argument("--note", default="", help="what you changed for this run (shown in the dashboard)")
    parser.add_argument("--report", action="store_true", help="also write the .md and .json report files to evals/results/")
    args = parser.parse_args()
    base = load_baseline(args.compare) if args.compare else None

    items = load_golden()
    queries = None
    if args.mode == "fusion":
        cache, queries, generated = VariantCache(VARIANTS_PATH), [], 0
        for it in items:
            variants, cached = cache.get(it["question"])
            generated += not cached
            queries.append([it["question"], *variants])
        print(f"Paraphrases: {len(items) - generated} from cache, {generated} generated ({VARIANTS_PATH.name})")
        flat = embed_texts([q for qs in queries for q in qs])
        vectors, i = [], 0
        for qs in queries:
            vectors.append(flat[i:i + len(qs)])
            i += len(qs)
    else:
        vectors = embed_texts([it["question"] for it in items])

    client = get_client()
    try:
        ranked_all = rank_questions(client, args.mode, items, vectors, queries=queries)
    finally:
        client.close()

    rec = build_record(args.mode, items, ranked_all, queries=queries)
    run_id = run_store.save_run(rec, note=args.note.strip())

    print(format_terminal_summary(rec, base))
    print(f"\nSaved as run #{run_id} in {run_store.DB_PATH.name}")
    if args.report:
        print(write_report(rec, base))


def write_report(rec, base=None):
    """Write the .md and .json files for one run to evals/results/; returns where."""
    RESULTS_DIR.mkdir(exist_ok=True)
    prefix = {"hybrid": "retrieval_hybrid", "fusion": "retrieval_fusion"}.get(rec["meta"]["mode"], "retrieval")
    stem = RESULTS_DIR / f"{prefix}_{datetime.strptime(rec['meta']['run_at'], '%Y-%m-%d %H:%M:%S').strftime('%Y%m%d_%H%M%S')}"
    md_path, json_path = stem.with_suffix(".md"), stem.with_suffix(".json")
    md_path.write_text(format_markdown(rec, base), encoding="utf-8")
    json_path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    return f"Report: {md_path}\nData:   {json_path}"


if __name__ == "__main__":
    main()
