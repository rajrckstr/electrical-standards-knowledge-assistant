"""In-memory BM25 (rank_bm25.BM25Okapi) over the chunk texts.

The index is rebuilt from the chunks stored in Qdrant on every run, so BM25
and dense search always see the same chunks. Fine for 86 chunks; a large
corpus would need a persisted sparse index instead.
"""

import re

from rank_bm25 import BM25Okapi

# Letters and digits only: "Zq,min" -> zq, min ; "NS_RXratioSCCmax" -> ns, rxratiosccmax.
# \w is Unicode-aware, so "α20" stays one token. No stemming.
TOKEN_RE = re.compile(r"[^\W_]+")
STOPWORDS = frozenset(
    "a an and are as at be by can do does for from how if in into is it its "
    "of on or that the their there this to used uses what when which with".split()
)


def tokenize(text):
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


class BM25Index:
    """BM25Okapi with library defaults (k1=1.5, b=0.75) over payload["text"]."""

    def __init__(self, payloads):
        self.payloads = list(payloads)
        if not self.payloads:
            raise ValueError("No chunks to index; run `python -m src.ingest` first.")
        self._bm25 = BM25Okapi([tokenize(p["text"]) for p in self.payloads])

    def rank(self, query):
        """Every chunk with its BM25 score, best first: [(payload, score), ...].

        A score of 0 means the chunk shares no (non-stopword) token with the query.
        """
        scores = self._bm25.get_scores(tokenize(query))
        order = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return [(self.payloads[i], float(scores[i])) for i in order]
