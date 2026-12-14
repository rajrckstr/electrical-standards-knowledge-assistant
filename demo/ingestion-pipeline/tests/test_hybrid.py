"""Offline tests for the BM25 tokenizer/index and RRF fusion (no API, no Qdrant)."""

import pytest

from src.retrieval.bm25 import BM25Index, tokenize
from src.retrieval.hybrid import rrf_fuse


@pytest.mark.parametrize(
    "text, tokens",
    [
        ("Ik3max", ["ik3max"]),
        ("Zq,min", ["zq", "min"]),
        ("NS_RXratioSCCmax", ["ns", "rxratiosccmax"]),
        ("R/X ratio", ["r", "x", "ratio"]),
        ("α20", ["α20"]),
        ("What is the cmax?", ["cmax"]),  # stopwords dropped, punctuation split off
    ],
)
def test_tokenize(text, tokens):
    assert tokenize(text) == tokens


def test_bm25_ranks_matching_chunk_first_and_scores_nonmatching_zero():
    payloads = [
        {"chunk_id": "a", "text": "Transformer impedance and ukr defaults"},
        {"chunk_id": "b", "text": "Voltage factor cmax and cmin for the network supply"},
        {"chunk_id": "c", "text": "Cable thermal withstand constants"},
    ]
    ranked = BM25Index(payloads).rank("Which cmax does the service use?")
    assert ranked[0][0]["chunk_id"] == "b"
    assert ranked[0][1] > 0
    assert all(score == 0 for _, score in ranked[1:])


def test_bm25_index_rejects_empty_corpus():
    with pytest.raises(ValueError):
        BM25Index([])


def test_rrf_scores_and_order():
    # b is 2nd in dense and 1st in BM25, so it beats a (1st in dense only).
    fused = rrf_fuse([["a", "b"], ["b", "c"]], k=60, depth=20)
    assert [cid for cid, _ in fused] == ["b", "a", "c"]
    scores = dict(fused)
    assert scores["b"] == pytest.approx(1 / 62 + 1 / 61)
    assert scores["a"] == pytest.approx(1 / 61)
    assert scores["c"] == pytest.approx(1 / 62)


def test_rrf_depth_cutoff_ignores_lower_ranks():
    fused = dict(rrf_fuse([["a", "b", "c"], ["c"]], k=60, depth=2))
    assert "c" in fused and fused["c"] == pytest.approx(1 / 61)  # only its BM25 rank counts
    assert fused["b"] == pytest.approx(1 / 62)


def test_rrf_k_controls_how_much_rank_one_dominates():
    flat = dict(rrf_fuse([["a", "b"]], k=60))
    steep = dict(rrf_fuse([["a", "b"]], k=2))
    assert flat["a"] / flat["b"] < 1.05   # k=60: rank 1 barely beats rank 2
    assert steep["a"] / steep["b"] > 1.3  # k=2: rank 1 clearly beats rank 2
