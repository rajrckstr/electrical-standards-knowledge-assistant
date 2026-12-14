"""Ingest the Markdown corpus: parse -> chunk -> embed -> Qdrant.

Run from demo/ingestion-pipeline:
    ../../.venv/bin/python -m src.ingest
"""

from collections import Counter
from pathlib import Path

from src.chunking.chunking import build_chunks
from src.embedding.embedding import MODEL, embed_texts
from src.vector_store.store import COLLECTION, DEFAULT_PATH, count, ensure_collection, get_client, upsert_chunks

CORPUS_DIR = Path(__file__).resolve().parents[1] / "docs"   # demo/ingestion-pipeline/docs


def load_chunks(corpus_dir=CORPUS_DIR):
    chunks = []
    for f in sorted(corpus_dir.glob("*.md")):
        chunks.extend(build_chunks(f.read_text(encoding="utf-8"), f.name))
    dupes = [cid for cid, n in Counter(c["chunk_id"] for c in chunks).items() if n > 1]
    if dupes:
        raise ValueError(f"duplicate chunk ids (identical chunks in one file?): {dupes}")
    return chunks


def main():
    chunks = load_chunks()
    print(chunks)
    files = sorted({c["metadata"]["source"] for c in chunks})
    print(f"Parsed {len(files)} files from {CORPUS_DIR} -> {len(chunks)} chunks")

    vectors = embed_texts([c["text"] for c in chunks])
    print(f"Embedded {len(vectors)} chunks with {MODEL}")

    client = get_client()
    try:
        ensure_collection(client)
        before = count(client)
        upsert_chunks(client, chunks, vectors)
        after = count(client)
    finally:
        client.close()
    print(f"Qdrant '{COLLECTION}' at {DEFAULT_PATH}: {before} points before, {after} after "
          f"({after - before} new, {len(chunks) - (after - before)} overwritten)")


if __name__ == "__main__":
    main()
