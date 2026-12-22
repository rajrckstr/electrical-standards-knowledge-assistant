"""Multi-query retrieval with RAG-Fusion.

1. gpt-4o-mini writes N_VARIANTS paraphrases of the whole question (temperature 0, JSON mode).
2. The original question plus the paraphrases each run the normal hybrid search (dense + BM25, RRF).
3. The per-query hybrid rankings are fused again with RRF: a chunk that ranks well for
   several wordings of the question rises; one that only a single wording finds sinks.

Variants come from an LLM, so for repeatable evals they are cached (VariantCache): the key is
the question, the model and a hash of the prompt, so a changed prompt generates new variants.
"""

import hashlib
import json
from pathlib import Path

from src.retrieval.hybrid import FUSION_DEPTH, RRF_K, hybrid_search, rrf_fuse

N_VARIANTS = 3
VARIANT_MODEL = "gpt-4o-mini"

VARIANT_PROMPT = """You rewrite questions for a search system over MV (medium-voltage) electrical calculation specifications.

Write {n} alternative versions of the user's question. Each version must:
- ask for exactly the same information as the original: no new topics, no answers, no explanations;
- keep every code identifier, symbol, value and unit exactly as written (for example Ik3max, NS_RXratioSCCmax, cmax, 185 mm², 20 °C);
- use different wording or sentence structure from the original and from the other versions.

Return only a JSON object: {{"variants": ["...", "..."]}} with exactly {n} strings."""


def prompt_hash(n=N_VARIANTS, model=VARIANT_MODEL):
    """Changes when the prompt, the model or N changes, so cached variants are not reused across them."""
    return hashlib.sha256(f"{model}\n{n}\n{VARIANT_PROMPT}".encode("utf-8")).hexdigest()[:8]


def _openai_complete(messages):
    from src.generation.llm import _get_client

    resp = _get_client().chat.completions.create(
        model=VARIANT_MODEL, temperature=0, response_format={"type": "json_object"}, messages=messages)
    return resp.choices[0].message.content


def parse_variants(raw, question, n=N_VARIANTS):
    """Model JSON -> up to n distinct paraphrases (stripped, none equal to the original)."""
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError) as e:
        raise ValueError(f"variant output is not JSON: {e}") from e
    items = data.get("variants") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ValueError('variant output has no "variants" list')
    seen, out = {question.strip().lower()}, []
    for v in items:
        if isinstance(v, str) and v.strip() and v.strip().lower() not in seen:
            seen.add(v.strip().lower())
            out.append(v.strip())
    if not out:
        raise ValueError("no usable variants (empty or identical to the question)")
    return out[:n]


def generate_variants(question, n=N_VARIANTS, complete=None):
    """n paraphrases of the question. `complete(messages) -> str` can be replaced (tests use a fake)."""
    messages = [{"role": "system", "content": VARIANT_PROMPT.format(n=n)},
                {"role": "user", "content": question}]
    return parse_variants((complete or _openai_complete)(messages), question, n)


class VariantCache:
    """JSONL cache of generated variants: one line per (question, model, prompt hash)."""

    def __init__(self, path):
        self.path = Path(path)
        self.entries = {}
        if self.path.exists():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    e = json.loads(line)
                    self.entries[(e["question"], e["model"], e["prompt_hash"])] = e["variants"]

    def get(self, question, n=N_VARIANTS, complete=None):
        """Cached variants, or generate, store and return new ones. Returns (variants, was_cached)."""
        key = (question, VARIANT_MODEL, prompt_hash(n))
        if key in self.entries:
            return self.entries[key], True
        variants = generate_variants(question, n, complete)
        self.entries[key] = variants
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"question": question, "model": VARIANT_MODEL, "prompt_hash": key[2],
                                "variants": variants}, ensure_ascii=False) + "\n")
        return variants, False


def fuse_query_rankings(per_query, k=RRF_K, depth=FUSION_DEPTH):
    """per_query: one hybrid_search result per query, the original question first.

    Returns every chunk, best first, as dicts:
      payload, rrf (fused across queries; 0.0 if in no query's top `depth`),
      dense / bm25 = the original question's (rank, score) for comparison,
      per_query = the chunk's hybrid rank for each query (same order as the queries).
    Chunks outside every top `depth` follow in the original question's hybrid order.
    """
    rankings = [[r["payload"]["chunk_id"] for r in ranked] for ranked in per_query]
    rank_maps = [{cid: i for i, cid in enumerate(ids, 1)} for ids in rankings]
    original = {r["payload"]["chunk_id"]: r for r in per_query[0]}

    fused = rrf_fuse(rankings, k, depth)
    fused_ids = {cid for cid, _ in fused}
    tail = [(cid, 0.0) for cid in rankings[0] if cid not in fused_ids]
    return [
        {"payload": original[cid]["payload"], "rrf": score,
         "dense": original[cid]["dense"], "bm25": original[cid]["bm25"],
         "per_query": [m.get(cid) for m in rank_maps]}
        for cid, score in fused + tail
    ]


def rag_fusion_search(client, index, queries, vectors, k=RRF_K, depth=FUSION_DEPTH):
    """Hybrid search for each query (original first), fused across queries with RRF."""
    return fuse_query_rankings([hybrid_search(client, index, q, v) for q, v in zip(queries, vectors)], k, depth)
