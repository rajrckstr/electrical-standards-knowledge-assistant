"""Hybrid retrieval: dense (Qdrant) + BM25 (rank_bm25), fused with Reciprocal Rank Fusion.

RRF ignores the raw scores (cosine and BM25 are on different scales) and uses
only ranks:  rrf(chunk) = sum over lists of 1 / (k + rank),  rank starting at 1,
counting only each list's top `depth` chunks.
"""

from src.vector_store.store import search

RRF_K = 60          # larger k = flatter curve: agreement between lists matters more than position
FUSION_DEPTH = 20   # each list contributes only its top 20


def rrf_fuse(rankings, k=RRF_K, depth=FUSION_DEPTH):
    """rankings: lists of ids, best first. Returns [(id, rrf_score), ...], best first.

    Ties keep first-seen order (the first ranking listed wins), so results are deterministic.
    """
    scores = {}
    for ranking in rankings:
        for rank, cid in enumerate(ranking[:depth], 1):
            scores[cid] = scores.get(cid, 0.0) + 1.0 / (k + rank)
    return sorted(scores.items(), key=lambda kv: kv[1], reverse=True)


def hybrid_search(client, index, query, vector, k=RRF_K, depth=FUSION_DEPTH):
    """Rank every chunk in `index` for one question.

    Returns a list of dicts, best first, covering all chunks:
      payload, rrf (0.0 if in neither top-`depth`),
      dense = (rank, cosine), bm25 = (rank, score) or None when the BM25 score is 0.
    Fused chunks come first; the rest follow in dense order.
    """
    dense = search(client, vector, len(index.payloads))
    sparse = [(p, s) for p, s in index.rank(query) if s > 0]  # zero score = no shared token, no RRF credit

    dense_rank = {p["chunk_id"]: (r, s) for r, (p, s) in enumerate(dense, 1)}
    bm25_rank = {p["chunk_id"]: (r, s) for r, (p, s) in enumerate(sparse, 1)}
    payloads = {p["chunk_id"]: p for p in index.payloads}

    fused = rrf_fuse([[p["chunk_id"] for p, _ in dense], [p["chunk_id"] for p, _ in sparse]], k, depth)
    fused_ids = {cid for cid, _ in fused}
    tail = [(p["chunk_id"], 0.0) for p, _ in dense if p["chunk_id"] not in fused_ids]

    return [
        {"payload": payloads[cid], "rrf": score, "dense": dense_rank.get(cid), "bm25": bm25_rank.get(cid)}
        for cid, score in fused + tail
    ]
