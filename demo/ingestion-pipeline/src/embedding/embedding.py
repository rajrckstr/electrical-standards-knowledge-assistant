"""Embeddings with OpenAI text-embedding-3-small.

Uses OPENAI_API_KEY and OPENAI_BASE_URL from .env (no default base URL in code).
"""

import os

from dotenv import find_dotenv, load_dotenv
from openai import OpenAI

MODEL = "text-embedding-3-small"
DIMENSIONS = 1536  # output size of text-embedding-3-small

_client = None


def _get_client():
    global _client
    if _client is None:
        load_dotenv(find_dotenv(usecwd=True))
        _client = OpenAI(
            api_key=os.getenv("OPENAI_API_KEY"),
            base_url=os.getenv("OPENAI_BASE_URL"),
        )
    return _client


def embed_texts(texts):
    """Embed a list of texts in one API call; returns vectors in input order."""
    if not texts:
        return []
    resp = _get_client().embeddings.create(model=MODEL, input=texts)
    vectors = [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]
    if len(vectors) != len(texts) or any(len(v) != DIMENSIONS for v in vectors):
        raise RuntimeError(f"unexpected embedding response: {len(vectors)} vectors for {len(texts)} texts")
    return vectors
