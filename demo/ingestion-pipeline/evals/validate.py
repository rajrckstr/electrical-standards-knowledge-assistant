"""Validation harness: answer each question end to end and check the cited source and expected facts.

Accepts both field styles:
  expected_source  (falls back to the first entry of `source`)
  expected_facts   (falls back to `must_include`)

Run from demo/ingestion-pipeline (close the notebook's Qdrant client first):
    ../../.venv/bin/python -m evals.validate
    ../../.venv/bin/python -m evals.validate path/to/questions.jsonl
"""

import argparse
import json
from pathlib import Path

from evals.retrieval_eval import GOLDEN_PATH
from src.answer import answer


def expected_source(q):
    if "expected_source" in q:
        return q["expected_source"]
    return q["source"][0] if isinstance(q.get("source"), list) else q.get("source")


def expected_facts(q):
    return q.get("expected_facts", q.get("must_include", []))


def validate_against(jsonl_path: Path) -> None:
    questions = [json.loads(line) for line in jsonl_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"\n  Validating {len(questions)} questions from {jsonl_path.name}…\n")

    hits = 0
    for q in questions:
        result = answer(q["question"], k=3)
        cited_sources = {cit["source"] for cit in result["citations"]}
        source_hit = expected_source(q) in cited_sources

        ans_lower = result["answer"].lower()
        facts_hit = sum(1 for fact in expected_facts(q) if fact.lower() in ans_lower)
        facts_total = len(expected_facts(q))

        verdict = "✓" if source_hit else "✗"
        print(f"  {verdict} {q['id']}")
        print(f"      Q: {q['question']}")
        print(f"      Cited: {', '.join(cited_sources)}")
        print(f"      Expected: {expected_source(q)}")
        print(f"      Facts matched: {facts_hit}/{facts_total}")
        print(f"      Latency: {result.get('latency_ms', '?')}ms")
        print()
        if source_hit:
            hits += 1

    print(f"  Source-match: {hits}/{len(questions)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("jsonl", nargs="?", type=Path, default=GOLDEN_PATH, help="questions file (default: golden set)")
    validate_against(parser.parse_args().jsonl)


if __name__ == "__main__":
    main()
