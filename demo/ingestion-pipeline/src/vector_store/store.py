"""Local-folder Qdrant store for the Markdown chunks.

Point ids are UUIDv5 values derived from chunk_id, so the same chunk always
maps to the same point and re-running ingestion overwrites instead of duplicating.
"""

import uuid
from pathlib import Path

from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from src.embedding.embedding import DIMENSIONS

COLLECTION = "md_calc_specs"
DEFAULT_PATH = Path(__file__).resolve().parents[2] / "qdrant_data"  # demo/ingestion-pipeline/qdrant_data
# Fixed namespace: changing it would give every chunk a new point id.
POINT_ID_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_DNS, "md_calc_specs.ingestion-pipeline.local")


def point_id(chunk_id):
    """Qdrant accepts only unsigned ints or UUIDs as point ids."""
    return str(uuid.uuid5(POINT_ID_NAMESPACE, chunk_id))


def get_client(path=DEFAULT_PATH):
    """Embedded Qdrant persisted to a local folder (one process at a time)."""
    return QdrantClient(path=str(path))


def ensure_collection(client):
    if not client.collection_exists(COLLECTION):
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config=VectorParams(size=DIMENSIONS, distance=Distance.COSINE),
        )


def upsert_chunks(client, chunks, vectors):
    points = [
        PointStruct(id=point_id(c["chunk_id"]), vector=v, payload={**c["metadata"], "text": c["text"]})
        for c, v in zip(chunks, vectors, strict=True)
    ]
    client.upsert(collection_name=COLLECTION, points=points)


def count(client):
    return client.count(collection_name=COLLECTION, exact=True).count


def scroll_all(client):
    """Payloads of every stored chunk (used to build the in-memory BM25 index)."""
    if not client.collection_exists(COLLECTION):
        return []
    out, offset = [], None
    while True:
        points, offset = client.scroll(
            collection_name=COLLECTION, limit=256, offset=offset, with_payload=True, with_vectors=False
        )
        out.extend(p.payload for p in points)
        if offset is None:
            return out


def search(client, vector, k):
    """Top-k points by cosine similarity: [(payload, score), ...]."""
    res = client.query_points(collection_name=COLLECTION, query=vector, limit=k, with_payload=True)
    return [(p.payload, p.score) for p in res.points]
