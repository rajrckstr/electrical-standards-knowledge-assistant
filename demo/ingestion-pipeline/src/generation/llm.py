"""Grounded answer generation with gpt-4o-mini (new call; demo/app/llm.py is not used).

Same key and base URL setup as src/embedding/embedding.py: OPENAI_API_KEY and
OPENAI_BASE_URL from .env (no default base URL in code).
"""

import json
import os
import time

from dotenv import find_dotenv, load_dotenv
from openai import OpenAI

from src.generation.prompt import EXAMPLE_CHUNK_IDS, REFUSAL, build_messages

CHAT_MODEL = "gpt-4o-mini"
TEMPERATURE = 0      # repeatable eval runs
MAX_RETRIES = 3      # OpenAI client's built-in retry with backoff (timeouts, 429, 5xx)
EXPECTED_KEYS = ("reasoning", "answer", "citations", "missing_information")

_client = None


def _get_client():
    global _client
    if _client is None:
        load_dotenv(find_dotenv(usecwd=True))
        _client = OpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL"),
            max_retries=MAX_RETRIES,
        )
    return _client


def parse_output(raw):
    """Model text -> (dict or None, error or None). Checks JSON validity and the four keys."""
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        return None, f"invalid JSON: {e}"
    if not isinstance(data, dict):
        return None, "JSON is not an object"
    missing = [k for k in EXPECTED_KEYS if k not in data]
    if missing:
        return data, f"missing keys: {missing}"
    if not isinstance(data["citations"], list):
        return data, "citations is not a list"
    return data, None


def check_answer(data, context_payloads, expected_sections=()):
    """Checks that need no LLM: refusal, citations outside the context, expected sections cited."""
    data = data or {}
    context_ids = {p["chunk_id"]: p["section_id"] for p in context_payloads}
    cited = [str(c) for c in data.get("citations") or []]
    answer = str(data.get("answer", ""))
    cited_sections = [context_ids[c] for c in cited if c in context_ids]
    return {
        "refused": answer.strip() == REFUSAL,
        "cited": cited,
        "cited_sections": cited_sections,
        "invalid_citations": [c for c in cited if c not in context_ids],          # not in the 5 chunks given
        "example_citations": [c for c in cited if c in EXAMPLE_CHUNK_IDS],        # copied from the prompt examples
        "uncited_in_text": [c for c in cited if c not in answer],                 # listed but no inline citation
        "expected_cited": sorted(set(expected_sections) & set(cited_sections)),
        "expected_in_context": sorted(set(expected_sections) & set(context_ids.values())),
    }


def generate_answer(question, context_payloads):
    """One grounded answer. Returns raw text, parsed JSON (or None), parse error, tokens and time."""
    messages = build_messages(question, context_payloads)
    start = time.perf_counter()
    resp = _get_client().chat.completions.create(
        model=CHAT_MODEL,
        messages=messages,
        temperature=TEMPERATURE,
        response_format={"type": "json_object"},   # JSON mode: output always parses as a JSON object
    )
    seconds = time.perf_counter() - start
    raw = resp.choices[0].message.content or ""
    data, error = parse_output(raw)
    return {
        "raw": raw,
        "parsed": data,
        "parse_error": error,
        "finish_reason": resp.choices[0].finish_reason,
        "prompt_tokens": resp.usage.prompt_tokens if resp.usage else None,
        "completion_tokens": resp.usage.completion_tokens if resp.usage else None,
        "seconds": round(seconds, 2),
    }
