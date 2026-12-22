"""Offline tests for multi-query + RAG-Fusion (fake LLM, synthetic hybrid rankings; no API or Qdrant)."""

import json

import pytest

from evals import retrieval_eval as ev
from src.retrieval import multi_query as mq

Q = "How is Ik3max calculated?"


def fake_complete(variants):
    calls = []

    def complete(messages):
        calls.append(messages)
        return json.dumps({"variants": variants})

    return complete, calls


def test_generate_variants_sends_question_and_cleans_output():
    complete, calls = fake_complete(["  What formula gives Ik3max? ", Q, "what formula gives ik3max?", "Ik3max: how is it computed?", "extra"])
    out = mq.generate_variants(Q, n=3, complete=complete)
    assert out == ["What formula gives Ik3max?", "Ik3max: how is it computed?", "extra"]   # stripped, no original, no duplicates
    assert calls[0][1] == {"role": "user", "content": Q}
    assert "exactly 3 strings" in calls[0][0]["content"]


def test_parse_variants_rejects_bad_output():
    for raw in ("not json", json.dumps({"other": []}), json.dumps({"variants": [Q, " "]})):
        with pytest.raises(ValueError):
            mq.parse_variants(raw, Q)


def test_cache_reuses_variants_and_regenerates_for_new_prompt(tmp_path, monkeypatch):
    path = tmp_path / "variants.jsonl"
    complete, calls = fake_complete(["v1", "v2", "v3"])
    assert mq.VariantCache(path).get(Q, complete=complete) == (["v1", "v2", "v3"], False)
    assert mq.VariantCache(path).get(Q, complete=complete) == (["v1", "v2", "v3"], True)   # read back from disk
    assert len(calls) == 1
    monkeypatch.setattr(mq, "VARIANT_PROMPT", mq.VARIANT_PROMPT + "\nChanged.")
    assert mq.VariantCache(path).get(Q, complete=complete)[1] is False                      # new prompt hash
    assert len(calls) == 2


def hybrid_list(order):
    """A fake hybrid_search result: every chunk, best first."""
    return [{"payload": {"chunk_id": c, "section_id": c, "source": c[0] + ".md", "section_title": c},
             "rrf": 0.1, "dense": (i, 0.5), "bm25": None} for i, c in enumerate(order, 1)]


def test_fuse_query_rankings_rewards_agreement_across_queries():
    per_query = [hybrid_list(["A", "B", "C", "D"]),      # original question
                 hybrid_list(["B", "A", "C", "D"]),
                 hybrid_list(["B", "C", "A", "D"])]
    fused = mq.fuse_query_rankings(per_query, k=60, depth=3)
    assert [r["payload"]["chunk_id"] for r in fused] == ["B", "A", "C", "D"]
    assert fused[0]["per_query"] == [2, 1, 1]
    assert fused[0]["dense"] == (2, 0.5)                 # original question's dense rank
    assert fused[-1]["rrf"] == 0.0                       # D is outside every top 3: tail, original order


def test_build_record_and_reports_in_fusion_mode():
    items = [{"id": "GS-001", "question": Q, "section_id": ["B"], "source": ["B.md"], "difficulty": "easy"}]
    fused = mq.fuse_query_rankings([hybrid_list(["A", "B", "C"]), hybrid_list(["B", "A", "C"]), hybrid_list(["B", "C", "A"])])
    rec = ev.build_record("fusion", items, [[{**r, "score": r["rrf"]} for r in fused]], queries=[[Q, "p1", "p2"]])
    assert rec["meta"]["queries_per_question"] == mq.N_VARIANTS + 1 and rec["items"][0]["queries"] == [Q, "p1", "p2"]
    base = ev.build_record("hybrid", items, [[{**r, "score": r["rrf"]} for r in hybrid_list(["A", "C", "B"])]])
    rows = ev.watch_rows(rec, base)
    assert rows == [{"id": "GS-001", "section": "B", "base_rank": 3, "rank": 1, "change": "▲ better"}]
    md = ev.format_markdown(rec, base)
    assert "## Watch list" in md and "RAG-Fusion" in md and "1. How is Ik3max calculated?" in md and "| 1 / 2 / 3 |" in md
    assert "GS-001  B" in ev.format_terminal_summary(rec, base)
