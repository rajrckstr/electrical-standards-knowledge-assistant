"""Retrieval eval: golden questions -> Qdrant top-k -> Hit@k and Recall@k.

Scored at two levels:
  section level: expected `section_id` values vs retrieved chunks' section_id
  file level:    expected `source` files vs retrieved chunks' source file

Modes:
  dense  (default) cosine search in Qdrant
  hybrid           dense + in-memory BM25 (rank_bm25), fused with RRF; each row
                   also shows the chunk's dense and BM25 rank and score

Output (evals/results/):
  retrieval[_hybrid]_<ts>.md    readable report (open in VS Code, Cmd+Shift+V to preview)
  retrieval[_hybrid]_<ts>.json  the same run as data, used by --compare
The terminal shows only the summary.

Run from demo/ingestion-pipeline (after src.ingest):
    ../../.venv/bin/python -m evals.retrieval_eval
    ../../.venv/bin/python -m evals.retrieval_eval --mode hybrid --compare evals/results/retrieval_<ts>.md
"""

import argparse
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from src.embedding.embedding import MODEL, embed_texts
from src.retrieval.bm25 import BM25Index
from src.retrieval.hybrid import FUSION_DEPTH, RRF_K, hybrid_search
from src.vector_store.store import COLLECTION, count, get_client, scroll_all, search

KS = (1, 3, 5)
LEVELS = ("section", "file")
METRICS = ("hit", "recall")
DIFFICULTIES = ("easy", "medium", "hard")
EVALS_DIR = Path(__file__).resolve().parent
GOLDEN_PATH = EVALS_DIR / "golden_set.jsonl"
RESULTS_DIR = EVALS_DIR / "results"


# ---------------------------------------------------------------- metrics

def hit_at_k(expected, retrieved, k):
    return 1.0 if set(expected) & set(retrieved[:k]) else 0.0


def recall_at_k(expected, retrieved, k):
    exp = set(expected)
    return len(exp & set(retrieved[:k])) / len(exp) if exp else 0.0


def dedupe(items):
    """Keep first occurrence order (several chunks can come from one file)."""
    return list(dict.fromkeys(items))


def score_item(item, results):
    """results: [(payload, score), ...] in rank order."""
    sections = [p["section_id"] for p, _ in results]
    out = {}
    for k in KS:
        # File level: the top-k *chunks* decide which files were retrieved.
        files_k = dedupe(p["source"] for p, _ in results[:k])
        out[("section", "hit", k)] = hit_at_k(item["section_id"], sections, k)
        out[("section", "recall", k)] = recall_at_k(item["section_id"], sections, k)
        out[("file", "hit", k)] = hit_at_k(item["source"], files_k, len(files_k))
        out[("file", "recall", k)] = recall_at_k(item["source"], files_k, len(files_k))
    return out


def mean(values):
    return sum(values) / len(values) if values else 0.0


# ---------------------------------------------------------------- run record (also the JSON sidecar)

def by_level(scores_list):
    """{level: {metric: [mean@k for k in KS]}} over a list of score_item dicts."""
    return {lv: {m: [mean([s[(lv, m, k)] for s in scores_list]) for k in KS] for m in METRICS} for lv in LEVELS}


def build_record(mode, items, ranked_all, top_k=max(KS)):
    """ranked_all: per question, every chunk best first as dicts with
    payload, score (cosine or RRF), dense=(rank, cosine), bm25=(rank, score) or None."""
    all_scores, out_items = [], []
    for item, ranked in zip(items, ranked_all):
        top = ranked[:top_k]
        s = score_item(item, [(r["payload"], r["score"]) for r in top])
        all_scores.append(s)
        shown = {r["payload"]["section_id"] for r in top}
        rows = [
            {"rank": i, "section_id": r["payload"]["section_id"], "source": r["payload"]["source"],
             "section_title": r["payload"]["section_title"], "expected": r["payload"]["section_id"] in item["section_id"],
             "score": r["score"], "dense": r["dense"], "bm25": r["bm25"]}
            for i, r in enumerate(ranked, 1)
        ]
        out_items.append({
            "id": item.get("id", "?"), "difficulty": item.get("difficulty", "?"), "question": item["question"],
            "expected_sections": item["section_id"], "expected_files": item["source"],
            "top": rows[:top_k],
            "missed": [r for r in rows if r["expected"] and r["section_id"] not in shown],
            "scores": by_level([s]),
        })
    groups = defaultdict(list)
    for it, s in zip(out_items, all_scores):
        groups[it["difficulty"]].append(s)
    meta = {"mode": mode, "collection": COLLECTION, "model": MODEL, "golden_set": GOLDEN_PATH.name,
            "questions": len(items), "top_k": top_k, "run_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
    if mode == "hybrid":
        meta.update({"rrf_k": RRF_K, "fusion_depth": FUSION_DEPTH, "bm25": "BM25Okapi (k1=1.5, b=0.75)"})
    return {"meta": meta, "summary": by_level(all_scores),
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
    meta, hybrid = rec["meta"], rec["meta"]["mode"] == "hybrid"
    w = [f"# Retrieval eval — {mode_label(meta)}", ""]
    w.append(f"Run {meta['run_at']} · collection `{meta['collection']}` · model `{meta['model']}` · "
             f"golden set `{meta['golden_set']}` ({meta['questions']} questions) · top {meta['top_k']} per question")
    if base:
        w.append(f"\nCompared with baseline: **{mode_label(base['meta'])}** ({base['meta']['run_at']}). ▲▼ = change vs baseline.")

    w += ["", "## Summary", "", "| Level | Metric | " + " | ".join(f"k={k}" for k in KS) + " |", "|---|---|" + "---:|" * len(KS)]
    for lv in LEVELS:
        for m in METRICS:
            vals = rec["summary"][lv][m]
            old = base["summary"][lv][m] if base else None
            cells = [f"{v:.2f}" + (delta(v, old[i]) if old else "") for i, v in enumerate(vals)]
            w.append(f"| {lv.capitalize()} | {m.capitalize()}@k | " + " | ".join(cells) + " |")

    w += ["", "### By difficulty (section level)", "",
          "| Difficulty | n | " + " | ".join(f"Hit@{k}" for k in KS) + " | " + " | ".join(f"Recall@{k}" for k in KS) + " |",
          "|---|---:|" + "---:|" * (2 * len(KS))]
    for d in DIFFICULTIES:
        g = rec["difficulty"].get(d)
        if g:
            old = base["difficulty"].get(d) if base else None
            cells = [f"{v:.2f}" + (delta(v, old[m][i]) if old else "") for m in METRICS for i, v in enumerate(g[m])]
            w.append(f"| {d} | {g['n']} | " + " | ".join(cells) + " |")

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
    if hybrid:
        w += ["Columns: **RRF** fused score · **Dense** rank (cosine) · **BM25** rank (score), `–` = BM25 score 0. "
              "Ranks are out of all chunks. ✗ rows = expected sections outside the top 5, at their real fused rank.", ""]
    else:
        w += ["✗ rows = expected sections outside the top 5, at their real dense rank (out of all chunks).", ""]
    for it in rec["items"]:
        w += [f"### {it['id']}", "",
              f"**{it['difficulty']}** · expected: **{', '.join(it['expected_sections'])}** · files: {', '.join(it['expected_files'])}",
              "", f"> {it['question']}", ""]
        if hybrid:
            w += ["| # | | Section | RRF | Dense | BM25 | File | Title |", "|---:|:---:|---|---:|---:|---:|---|---|"]
        else:
            w += ["| # | | Section | Cosine | File | Title |", "|---:|:---:|---|---:|---|---|"]
        for r in it["top"] + it["missed"]:
            missed = r in it["missed"]
            mark = "✗" if missed else ("✓" if r["expected"] else "")
            sid = f"**{r['section_id']}**" if r["expected"] else r["section_id"]
            if missed:
                sid += " *(missed)*"
            if hybrid:
                w.append(f"| {r['rank']} | {mark} | {sid} | {r['score']:.4f} | {rank_cell(r['dense'], '.3f')} | "
                         f"{rank_cell(r['bm25'], '.2f')} | {r['source']} | {r['section_title']} |")
            else:
                w.append(f"| {r['rank']} | {mark} | {sid} | {r['score']:.3f} | {r['source']} | {r['section_title']} |")
        w += ["", "| | " + " | ".join(f"Hit@{k} | Recall@{k}" for k in KS) + " |", "|---|" + "---:|" * (2 * len(KS))]
        for lv in LEVELS:
            sc = it["scores"][lv]
            w.append(f"| {lv.capitalize()} | " + " | ".join(f"{sc['hit'][i]:.0f} | {sc['recall'][i]:.2f}" for i in range(len(KS))) + " |")
        w.append("")
    return "\n".join(w) + "\n"


def format_terminal_summary(rec, base=None):
    w = [f"Retrieval eval  |  {mode_label(rec['meta'])}  |  {rec['meta']['questions']} questions"]
    if base:
        w.append(f"Baseline: {run_name(base['meta'])}")
    w.append(f"  {'':18}" + "".join(f"{'k=' + str(k):>15}" for k in KS))
    for lv in LEVELS:
        for m in METRICS:
            vals = rec["summary"][lv][m]
            old = base["summary"][lv][m] if base else None
            cells = "".join(f"{f'{v:.2f}' + (delta(v, old[i]) if old else ''):>15}" for i, v in enumerate(vals))
            w.append(f"  {lv.capitalize() + ' ' + m.capitalize() + '@k':18}{cells}")
    return "\n".join(w)


def load_baseline(path):
    """Accepts a report's .md or .json path; reads the .json sidecar."""
    sidecar = Path(path).with_suffix(".json")
    if not sidecar.exists():
        raise SystemExit(f"No JSON sidecar at {sidecar} (only reports from this version can be compared).")
    return json.loads(sidecar.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- run

def load_golden(path=GOLDEN_PATH):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def rank_questions(client, mode, items, vectors, index=None):
    """Per question, every chunk best first (dicts with payload, score, dense, bm25).

    Dense mode ranks all chunks too, so missed expected sections show their real rank.
    """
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
    parser.add_argument("--mode", choices=("dense", "hybrid"), default="dense")
    parser.add_argument("--compare", metavar="REPORT", help="earlier report (.md or .json) to show changes against")
    args = parser.parse_args()
    base = load_baseline(args.compare) if args.compare else None

    items = load_golden()
    vectors = embed_texts([it["question"] for it in items])

    client = get_client()
    try:
        ranked_all = rank_questions(client, args.mode, items, vectors)
    finally:
        client.close()

    rec = build_record(args.mode, items, ranked_all)
    RESULTS_DIR.mkdir(exist_ok=True)
    prefix = "retrieval_hybrid" if args.mode == "hybrid" else "retrieval"
    stem = RESULTS_DIR / f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    md_path, json_path = stem.with_suffix(".md"), stem.with_suffix(".json")
    md_path.write_text(format_markdown(rec, base), encoding="utf-8")
    json_path.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")

    print(format_terminal_summary(rec, base))
    print(f"\nReport: {md_path}\nData:   {json_path}")


if __name__ == "__main__":
    main()
