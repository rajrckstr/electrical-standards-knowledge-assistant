"""End-to-end answer: question -> hybrid top-k chunks -> grounded gpt-4o-mini answer.

    from src.answer import answer
    result = answer("What default voltage factors cmax and cmin ...?", k=3)
    result["answer"], result["citations"], result["latency_ms"]

The Qdrant client and BM25 index are opened on the first call and reused; they are
closed when the program exits (or call close()). While open, the local Qdrant folder
is locked for other processes.
"""

import atexit
import time

from src.embedding.embedding import embed_texts
from src.generation.llm import generate_answer
from src.retrieval.bm25 import BM25Index
from src.retrieval.hybrid import hybrid_search
from src.vector_store.store import get_client, scroll_all

DEFAULT_K = 3
_state = {}


def _resources():
    if not _state:
        client = get_client()
        _state["client"] = client
        _state["index"] = BM25Index(scroll_all(client))
        atexit.register(close)
    return _state["client"], _state["index"]


def close():
    """Release the Qdrant folder lock (also runs automatically at exit)."""
    client = _state.get("client")
    _state.clear()
    if client is not None:
        client.close()


def retrieve(question, k=DEFAULT_K):
    """Hybrid (dense + BM25, RRF) top-k chunk payloads."""
    client, index = _resources()
    vector = embed_texts([question])[0]
    return [r["payload"] for r in hybrid_search(client, index, question, vector)[:k]]


def resolve_citations(cited_ids, context):
    """Cited chunk_ids -> [{chunk_id, section_id, source}] for chunks that were in the context.

    Ids that were not in the context are returned separately, so a made-up citation
    can never count as a source hit.
    """
    by_id = {p["chunk_id"]: p for p in context}
    citations, invalid = [], []
    for cid in dict.fromkeys(str(c) for c in cited_ids or []):
        p = by_id.get(cid)
        if p is None:
            invalid.append(cid)
        else:
            citations.append({"chunk_id": cid, "section_id": p["section_id"], "source": p["source"]})
    return citations, invalid


def answer(question, k=DEFAULT_K, *, retriever=None, llm=None):
    """Answer one question. `retriever` and `llm` can be replaced (tests use fakes)."""
    start = time.perf_counter()
    context = (retriever or retrieve)(question, k)
    out = (llm or generate_answer)(question, context)
    data = out.get("parsed") or {}
    citations, invalid = resolve_citations(data.get("citations"), context)
    return {
        "question": question,
        "answer": str(data.get("answer", "")),
        "citations": citations,
        "invalid_citations": invalid,
        "missing_information": data.get("missing_information", ""),
        "reasoning": data.get("reasoning", []),
        "context": [{"chunk_id": p["chunk_id"], "section_id": p["section_id"], "source": p["source"]} for p in context],
        "parse_error": out.get("parse_error"),
        "latency_ms": round((time.perf_counter() - start) * 1000),   # end to end: retrieval + LLM
        "prompt_tokens": out.get("prompt_tokens"),
        "completion_tokens": out.get("completion_tokens"),
    }
