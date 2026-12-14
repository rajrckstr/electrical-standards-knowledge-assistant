"""Offline smoke tests for the mp2_rag.py terminal entry point (fakes, no API or Qdrant)."""

import mp2_rag

CTX = [
    {"chunk_id": "aaaa000000000001", "section_id": "NSI-01", "source": "01_network_supply_impedance.md", "text": "cmax = 1.10"},
    {"chunk_id": "bbbb000000000002", "section_id": "TRI-01", "source": "02_transformer_impedance.md", "text": "ukr"},
]


def fake_llm(question, context):
    parsed = {"reasoning": [], "answer": "cmax is 1.10 [aaaa000000000001 | NSI-01 | 01_network_supply_impedance.md].",
              "citations": ["aaaa000000000001", "zzzz000000000000"], "missing_information": ""}
    return {"parsed": parsed, "parse_error": None, "seconds": 0.0, "prompt_tokens": 10, "completion_tokens": 5}


def test_ask_and_format_show_answer_sources_and_context():
    result, context = mp2_rag.ask("What is cmax?", 2, retriever=lambda q, k: CTX[:k], llm=fake_llm)
    out = mp2_rag.format_result(result, context, show_context=True)
    assert "cmax is 1.10" in out
    assert "[1] NSI-01 · 01_network_supply_impedance.md" in out
    assert "zzzz000000000000" in out                 # invalid citation is flagged
    assert "2. TRI-01 · 02_transformer_impedance.md" in out
    assert "10 → 5 tokens" in out


def test_main_stops_with_clear_message_when_env_missing(monkeypatch):
    monkeypatch.setattr(mp2_rag, "check_env", lambda: ["OPENAI_BASE_URL"])
    try:
        mp2_rag.main(["question"])
    except SystemExit as e:
        assert "Missing OPENAI_BASE_URL" in str(e.code)
    else:
        raise AssertionError("main() should exit when .env is incomplete")


def test_validate_runs_harness_on_each_question_set(monkeypatch):
    import evals.validate
    seen = []
    monkeypatch.setattr(evals.validate, "validate_against", seen.append)
    mp2_rag.validate()
    assert [p.name for p in seen] == ["golden_set.jsonl", "predefined_questions.jsonl"]
    assert all(p.exists() for p in seen)
    seen.clear()
    mp2_rag.validate("predefined")
    assert [p.name for p in seen] == ["predefined_questions.jsonl"]


def test_main_stops_when_vector_store_is_empty(monkeypatch):
    monkeypatch.setattr(mp2_rag, "check_env", lambda: [])
    monkeypatch.setattr(mp2_rag, "index_count", lambda: 0)
    try:
        mp2_rag.main(["How is Ik3max calculated?"])
    except SystemExit as e:
        assert "python mp2_rag.py --ingest" in str(e.code)
    else:
        raise AssertionError("main() should exit when the vector store is empty")


def test_main_ingest_flag_runs_ingest_and_exits(monkeypatch):
    calls = []
    monkeypatch.setattr(mp2_rag, "check_env", lambda: [])
    monkeypatch.setattr(mp2_rag, "ingest", lambda: calls.append("ingest") or 86)
    monkeypatch.setattr(mp2_rag, "index_count", lambda: calls.append("count") or 86)
    mp2_rag.main(["--ingest"])
    assert calls == ["ingest"]
