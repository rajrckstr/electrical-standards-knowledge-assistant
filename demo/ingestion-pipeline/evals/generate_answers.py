"""Generate grounded answers for the golden questions: hybrid top-k -> gpt-4o-mini -> JSON answer.

Output (evals/results/):
  answers_<ts>.jsonl  one record per question (input for the accuracy / groundedness judge)
  answers_<ts>.md     readable report (VS Code: Cmd+Shift+V)

Checks here need no LLM: valid JSON, refusal, citations outside the context, citations
copied from the prompt examples, and whether an expected section was cited.

Run from demo/ingestion-pipeline (after src.ingest; close the notebook's Qdrant client first):
    ../../.venv/bin/python -m evals.generate_answers            # top 3
    ../../.venv/bin/python -m evals.generate_answers --top-k 5
"""

import argparse
import json
from datetime import datetime

from evals.retrieval_eval import GOLDEN_PATH, GOLDEN_VERSION, RESULTS_DIR, golden_fingerprint, load_golden, rank_questions
from src.embedding.embedding import embed_texts
from src.generation.llm import CHAT_MODEL, TEMPERATURE, check_answer, generate_answer
from src.retrieval.hybrid import FUSION_DEPTH, RRF_K
from src.vector_store.store import get_client

TOP_K = 3   # learner: Hit@3/Recall@3 equal Hit@5/Recall@5 on the golden set; fewer input tokens


def retrieve_contexts(items, top_k):
    """Hybrid top-k payloads per question (the same ranking the retrieval eval scores)."""
    vectors = embed_texts([it["question"] for it in items])
    client = get_client()
    try:
        ranked_all = rank_questions(client, "hybrid", items, vectors)
    finally:
        client.close()   # release the Qdrant folder lock before the slower LLM calls
    return [[r["payload"] for r in ranked[:top_k]] for ranked in ranked_all]


def yes_no(flag):
    return "✅" if flag else "❌"


def format_markdown(meta, records):
    n = len(records)
    ok = [r for r in records if not r["parse_error"]]
    w = [f"# Answer generation — {meta['model']} (temperature {meta['temperature']})", ""]
    w.append(f"Run {meta['run_at']} · retrieval: hybrid top {meta['top_k']} (RRF k={meta['rrf_k']}) · "
             f"golden set `{meta['golden_set']}` ({n} questions) · tokens in/out {meta['prompt_tokens']}/{meta['completion_tokens']}")
    w += ["", "## Summary", "", "| Check | Count |", "|---|---:|",
          f"| Valid JSON with all four keys | {len(ok)} / {n} |",
          f"| Refused (\"I don't know the answer.\") | {sum(r['checks']['refused'] for r in records)} |",
          f"| Answers with a citation outside the {meta['top_k']} chunks | {sum(bool(r['checks']['invalid_citations']) for r in records)} |",
          f"| Answers citing a prompt-example chunk | {sum(bool(r['checks']['example_citations']) for r in records)} |",
          f"| Expected section was in the context | {sum(bool(r['checks']['expected_in_context']) for r in records)} / {n} |",
          f"| Expected section was cited | {sum(bool(r['checks']['expected_cited']) for r in records)} / {n} |",
          f"| Missing information reported | {sum(bool((r['parsed'] or {}).get('missing_information')) for r in records)} |"]

    w += ["", "## Overview", "",
          "| ID | Difficulty | JSON | Refused | Cited sections | Expected | Expected in context | Expected cited | Bad citations |",
          "|---|---|:---:|:---:|---|---|:---:|:---:|---|"]
    for r in records:
        c = r["checks"]
        bad = ", ".join(c["invalid_citations"]) or "—"
        w.append(f"| [{r['id']}](#{r['id'].lower()}) | {r['difficulty']} | {yes_no(not r['parse_error'])} | "
                 f"{'yes' if c['refused'] else ''} | {', '.join(c['cited_sections']) or '—'} | {', '.join(r['expected_sections'])} | "
                 f"{yes_no(c['expected_in_context'])} | {yes_no(c['expected_cited'])} | {bad} |")

    w += ["", "## Per question", ""]
    for r in records:
        p, c = r["parsed"] or {}, r["checks"]
        w += [f"### {r['id']}", "",
              f"**{r['difficulty']}** · expected: **{', '.join(r['expected_sections'])}** · "
              f"{r['prompt_tokens']} → {r['completion_tokens']} tokens · {r['seconds']} s", "",
              f"> {r['question']}", "",
              f"**Context given (hybrid top {meta['top_k']}):** " + ", ".join(
                  f"**{s}**" if s in r["expected_sections"] else s for s in r["context_sections"]), ""]
        if r["parse_error"]:
            w += [f"**Parse error:** {r['parse_error']}", "", "```", r["raw"], "```", ""]
            continue
        w += ["**Answer**", "", str(p.get("answer", "")), ""]
        if p.get("missing_information"):
            w += [f"**Missing information:** {p['missing_information']}", ""]
        reasoning = p.get("reasoning") or []
        if isinstance(reasoning, list) and reasoning:
            w += ["**Reasoning**", ""] + [f"- {b}" for b in reasoning] + [""]
        w += [f"**Ideal answer:** {r['ideal_answer']}", ""]
        flags = [f"cited sections: {', '.join(c['cited_sections']) or '—'}"]
        if c["invalid_citations"]:
            flags.append(f"⚠ citations not in context: {', '.join(c['invalid_citations'])}")
        if c["example_citations"]:
            flags.append(f"⚠ copied example citations: {', '.join(c['example_citations'])}")
        if c["uncited_in_text"]:
            flags.append(f"listed in citations but not cited inline: {', '.join(c['uncited_in_text'])}")
        w += ["**Checks:** " + " · ".join(flags), ""]
    return "\n".join(w) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--top-k", type=int, default=TOP_K)
    args = parser.parse_args()

    items = load_golden()
    contexts = retrieve_contexts(items, args.top_k)

    records = []
    for i, (item, ctx) in enumerate(zip(items, contexts), 1):
        out = generate_answer(item["question"], ctx)
        records.append({
            "id": item["id"], "difficulty": item.get("difficulty", "?"), "question": item["question"],
            "ideal_answer": item.get("ideal_answer", ""), "must_include": item.get("must_include", []),
            "must_not_include": item.get("must_not_include", []), "expected_sections": item["section_id"],
            "context_chunk_ids": [p["chunk_id"] for p in ctx], "context_sections": [p["section_id"] for p in ctx],
            "contexts": [{"chunk_id": p["chunk_id"], "section_id": p["section_id"], "source": p["source"], "text": p["text"]} for p in ctx],
            **out,
            "checks": check_answer(out["parsed"], ctx, item["section_id"]),
        })
        print(f"  {i:>2}/{len(items)} {item['id']}  {out['seconds']:>5.1f}s  {'ok' if not out['parse_error'] else out['parse_error']}")

    meta = {"model": CHAT_MODEL, "temperature": TEMPERATURE, "top_k": args.top_k, "rrf_k": RRF_K,
            "fusion_depth": FUSION_DEPTH, "golden_set": GOLDEN_PATH.name,
            "golden_version": GOLDEN_VERSION, "golden_sha": golden_fingerprint(),
            "run_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "prompt_tokens": sum(r["prompt_tokens"] or 0 for r in records),
            "completion_tokens": sum(r["completion_tokens"] or 0 for r in records)}

    RESULTS_DIR.mkdir(exist_ok=True)
    stem = RESULTS_DIR / f"answers_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    with stem.with_suffix(".jsonl").open("w", encoding="utf-8") as f:
        f.write(json.dumps({"meta": meta}, ensure_ascii=False) + "\n")
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    stem.with_suffix(".md").write_text(format_markdown(meta, records), encoding="utf-8")

    n = len(records)
    print(f"\nValid JSON {sum(not r['parse_error'] for r in records)}/{n} · refused {sum(r['checks']['refused'] for r in records)} · "
          f"bad citations {sum(bool(r['checks']['invalid_citations']) for r in records)} · "
          f"expected section cited {sum(bool(r['checks']['expected_cited']) for r in records)}/{n} · "
          f"tokens in/out {meta['prompt_tokens']}/{meta['completion_tokens']}")
    print(f"Report: {stem.with_suffix('.md')}\nData:   {stem.with_suffix('.jsonl')}")


if __name__ == "__main__":
    main()
