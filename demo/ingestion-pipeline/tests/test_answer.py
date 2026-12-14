"""Offline tests for answer() and the validation harness (fake retriever and LLM, no API or Qdrant)."""

import json

import evals.validate as validate
from src.answer import answer, resolve_citations

CTX = [
    {"chunk_id": "aaaa000000000001", "section_id": "NSI-01", "source": "01_network_supply_impedance.md", "text": "cmax = 1.10"},
    {"chunk_id": "bbbb000000000002", "section_id": "TRI-01", "source": "02_transformer_impedance.md", "text": "ukr"},
]


def fake_llm(question, context):
    parsed = {"reasoning": [], "answer": "cmax is 1.10 and cmin is 1.0 [aaaa000000000001 | NSI-01 | 01_network_supply_impedance.md].",
              "citations": ["aaaa000000000001", "zzzz000000000000"], "missing_information": ""}
    return {"parsed": parsed, "parse_error": None, "seconds": 0.0, "prompt_tokens": 1, "completion_tokens": 1}


def test_resolve_citations_keeps_context_chunks_and_separates_invalid():
    cits, invalid = resolve_citations(["aaaa000000000001", "zzzz000000000000", "aaaa000000000001"], CTX)
    assert cits == [{"chunk_id": "aaaa000000000001", "section_id": "NSI-01", "source": "01_network_supply_impedance.md"}]
    assert invalid == ["zzzz000000000000"]


def test_answer_shape_with_fakes():
    r = answer("What is cmax?", k=2, retriever=lambda q, k: CTX[:k], llm=fake_llm)
    assert r["answer"].startswith("cmax is 1.10")
    assert [c["source"] for c in r["citations"]] == ["01_network_supply_impedance.md"]
    assert r["invalid_citations"] == ["zzzz000000000000"]
    assert isinstance(r["latency_ms"], int) and len(r["context"]) == 2


def test_answer_handles_unparseable_output():
    bad = lambda q, c: {"parsed": None, "parse_error": "invalid JSON", "seconds": 0.0}
    r = answer("q", retriever=lambda q, k: CTX, llm=bad)
    assert r["answer"] == "" and r["citations"] == [] and r["parse_error"] == "invalid JSON"


def test_field_name_fallbacks():
    assert validate.expected_source({"expected_source": "a.md", "source": ["b.md"]}) == "a.md"
    assert validate.expected_source({"source": ["b.md"]}) == "b.md"
    assert validate.expected_facts({"expected_facts": ["x"], "must_include": ["y"]}) == ["x"]
    assert validate.expected_facts({"must_include": ["y"]}) == ["y"]


def test_validate_against_prints_source_match_and_facts(tmp_path, monkeypatch, capsys):
    rows = [
        {"id": "Q1", "question": "cmax?", "expected_source": "01_network_supply_impedance.md", "expected_facts": ["1.10", "1.0", "Zq,min"]},
        {"id": "Q2", "question": "ukr?", "source": ["02_transformer_impedance.md"], "must_include": ["ukr"]},
    ]
    path = tmp_path / "q.jsonl"
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    monkeypatch.setattr(validate, "answer", lambda question, k=3: answer(question, k, retriever=lambda q, k: CTX, llm=fake_llm))

    validate.validate_against(path)
    out = capsys.readouterr().out
    assert "✓ Q1" in out and "Facts matched: 2/3" in out
    assert "✗ Q2" in out          # fake answer cites only file 01
    assert "Source-match: 1/2" in out
