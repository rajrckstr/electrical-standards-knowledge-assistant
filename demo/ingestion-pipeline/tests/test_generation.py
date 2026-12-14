"""Offline tests for prompt building, output parsing and the no-LLM answer checks."""

import json

from src.generation.llm import check_answer, parse_output
from src.generation.prompt import EXAMPLE_CHUNK_IDS, REFUSAL, STRUCTURED_COT_PROMPT, build_messages, format_context

CTX = [
    {"chunk_id": "aaaa000000000001", "section_id": "NSI-01", "source": "01_network_supply_impedance.md", "text": "Zq,min = cmax × Un² / Sk,max"},
    {"chunk_id": "bbbb000000000002", "section_id": "NSI-02", "source": "01_network_supply_impedance.md", "text": "Xq from R/X"},
]


def test_context_headers_match_prompt_format():
    ctx = format_context(CTX)
    assert ctx.startswith("<context>") and ctx.endswith("</context>")
    assert "[aaaa000000000001 | NSI-01 | 01_network_supply_impedance.md]\nZq,min" in ctx
    assert "[chunk_id | section_id | source]" in STRUCTURED_COT_PROMPT   # the format the prompt tells the model to copy


def test_build_messages_system_then_context_and_question():
    msgs = build_messages("What is cmax?", CTX)
    assert [m["role"] for m in msgs] == ["system", "user"]
    assert msgs[0]["content"] == STRUCTURED_COT_PROMPT
    assert msgs[1]["content"].endswith("QUESTION: What is cmax?")
    assert "JSON" in msgs[0]["content"]   # OpenAI JSON mode requires the word JSON in the messages


def test_prompt_examples_avoid_golden_sections():
    for sid in ("NSI-01", "NSI-04", "CAR-01", "CAR-02", "CAR-04", "CAR-06", "TW-02", "CS-01"):
        assert f"| {sid} |" not in STRUCTURED_COT_PROMPT
    assert all(cid in STRUCTURED_COT_PROMPT for cid in EXAMPLE_CHUNK_IDS)


def test_parse_output_valid_invalid_and_missing_keys():
    good = json.dumps({"reasoning": [], "answer": "x", "citations": [], "missing_information": ""})
    assert parse_output(good) == (json.loads(good), None)
    data, err = parse_output("not json")
    assert data is None and err.startswith("invalid JSON")
    data, err = parse_output(json.dumps({"answer": "x"}))
    assert "missing keys" in err


def test_check_answer_flags_bad_and_example_citations():
    data = {"answer": f"cmax = 1.10 [aaaa000000000001 | NSI-01 | 01_network_supply_impedance.md].",
            "citations": ["aaaa000000000001", "ffff000000000009", "b481333610fccd9e"]}
    c = check_answer(data, CTX, expected_sections=["NSI-01"])
    assert c["cited_sections"] == ["NSI-01"]
    assert c["invalid_citations"] == ["ffff000000000009", "b481333610fccd9e"]
    assert c["example_citations"] == ["b481333610fccd9e"]
    assert c["expected_cited"] == ["NSI-01"] and c["expected_in_context"] == ["NSI-01"]
    assert c["refused"] is False


def test_check_answer_refusal_and_none():
    assert check_answer({"answer": REFUSAL, "citations": []}, CTX)["refused"] is True
    c = check_answer(None, CTX, ["NSI-04"])   # unparseable output still produces checks
    assert c["cited"] == [] and c["expected_in_context"] == []
