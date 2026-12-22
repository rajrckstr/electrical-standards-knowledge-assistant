"""Offline tests for Precision@k in the retrieval eval (no API or Qdrant)."""

from evals import retrieval_eval as ev


def payload(section, source):
    return {"section_id": section, "source": source, "section_title": section, "chunk_id": section}


# Six chunks: file a.md has A1-A3, file b.md has B1-B3.
CHUNKS = [payload(s, "a.md") for s in ("A1", "A2", "A3")] + [payload(s, "b.md") for s in ("B1", "B2", "B3")]


def ranked(order):
    by_id = {p["section_id"]: p for p in CHUNKS}
    return [{"payload": by_id[s], "score": 1.0 / i, "dense": (i, 0.5), "bm25": None} for i, s in enumerate(order, 1)]


def test_precision_at_k_counts_relevant_share_of_top_k():
    assert ev.precision_at_k(["A1"], ["A1", "B1", "B2"], 3) == 1 / 3
    assert ev.precision_at_k(["A1", "A2"], ["A2", "A1", "B1"], 3) == 2 / 3
    assert ev.precision_at_k(["A1"], ["B1", "B2", "B3"], 3) == 0.0
    assert ev.precision_at_k(["A1"], ["A1", "B1"], 1) == 1.0


def test_file_precision_counts_chunks_not_distinct_files():
    item = {"section_id": ["A1"], "source": ["a.md"]}
    results = [(r["payload"], r["score"]) for r in ranked(["A1", "A2", "B1"])]
    s = ev.score_item(item, results)
    assert s[("section", "precision", 3)] == 1 / 3     # only A1 is the expected section
    assert s[("file", "precision", 3)] == 2 / 3        # A1 and A2 both come from a.md
    assert s[("file", "recall", 3)] == 1.0             # recall still dedupes files


def test_precision_ceiling_and_record_summary():
    items = [
        {"id": "Q1", "question": "q1", "section_id": ["A1"], "source": ["a.md"], "difficulty": "easy"},
        {"id": "Q2", "question": "q2", "section_id": ["B1", "B2"], "source": ["b.md"], "difficulty": "hard"},
    ]
    rec = ev.build_record("dense", items, [ranked(["A1", "A2", "A3", "B1", "B2", "B3"]),
                                           ranked(["B1", "B2", "B3", "A1", "A2", "A3"])])
    k3 = ev.KS.index(3)
    assert abs(rec["summary"]["section"]["precision"][k3] - (1 / 3 + 2 / 3) / 2) < 1e-9
    assert abs(rec["precision_max"]["section"][k3] - (1 / 3 + 2 / 3) / 2) < 1e-9   # perfect retrieval reaches the max
    assert rec["precision_max"]["file"][k3] == 1.0                                  # each file has 3 chunks
    out = ev.format_terminal_summary(rec)
    assert "Section Precision@k" in out and "Section Precision@k max" in out
    assert "Precision@k max" in ev.format_markdown(rec)


def test_reports_compare_against_baseline_without_precision():
    items = [{"id": "Q1", "question": "q1", "section_id": ["A1"], "source": ["a.md"], "difficulty": "easy"}]
    rec = ev.build_record("dense", items, [ranked(["A1", "A2", "A3", "B1", "B2", "B3"])])
    old = ev.build_record("dense", items, [ranked(["B1", "A1", "A2", "A3", "B2", "B3"])])
    for lv in ev.LEVELS:                       # simulate a report written before precision existed
        old["summary"][lv].pop("precision")
    old["difficulty"]["easy"].pop("precision")
    old.pop("precision_max")
    assert "Precision@k" in ev.format_terminal_summary(rec, old)
    assert "Precision@k" in ev.format_markdown(rec, old)


def test_live_golden_set_matches_frozen_copy_of_its_version():
    frozen = ev.EVALS_DIR / "golden_sets" / f"golden_set_{ev.GOLDEN_VERSION}.jsonl"
    assert frozen.exists(), f"freeze the golden set as {frozen.name} (see evals/golden_sets/CHANGELOG.md)"
    assert ev.GOLDEN_PATH.read_bytes() == frozen.read_bytes(), (
        "golden_set.jsonl changed: bump GOLDEN_VERSION, freeze a new copy and add a CHANGELOG entry")
    assert f"## {ev.GOLDEN_VERSION} " in (ev.EVALS_DIR / "golden_sets" / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"`{ev.golden_fingerprint()}`" in (ev.EVALS_DIR / "golden_sets" / "CHANGELOG.md").read_text(encoding="utf-8")


def test_compare_warns_when_golden_set_differs():
    meta = {"golden_version": "v2", "golden_sha": "bbbb2222"}
    assert ev.golden_mismatch(meta, {"golden_version": "v2", "golden_sha": "bbbb2222"}) is None
    assert "v1 → v2" in ev.golden_mismatch(meta, {"golden_version": "v1", "golden_sha": "aaaa1111"})
    assert "no golden-set version" in ev.golden_mismatch(meta, {})
