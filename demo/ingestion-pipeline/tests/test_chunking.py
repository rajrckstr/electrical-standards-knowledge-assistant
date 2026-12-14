"""Offline tests for the confirmed Markdown chunking design (no API calls).

Run from demo/ingestion-pipeline:
    ../../.venv/bin/python -m pytest
"""

import json
import re
from pathlib import Path

import pytest

from src.chunking.chunking import build_chunks, chunk_markdown
from src.ingest import CORPUS_DIR, load_chunks

GOLDEN = Path(__file__).resolve().parents[1] / "evals" / "golden_set.jsonl"
METADATA_KEYS = {"doc_id", "title", "chunk_id", "section_id", "section_title",
                 "standards", "microservice", "doc_type", "source"}

SAMPLE = """---
doc_id: T-DOC
title: Test Document
microservice: test-service
standards_cited_in_sources: [IEC 1, IEC 2]
---

# Test Document

Intro paragraph.

## TD-01 · First section

Calculation: something.

```
# not a heading, just a comment in a code block
x = 1
```

## TD-02 · Second section

More text.
"""


@pytest.fixture(scope="module")
def corpus_chunks():
    return load_chunks()


def test_front_matter_is_metadata_not_text():
    chunks = build_chunks(SAMPLE, "sample.md")
    assert all("doc_id:" not in c["text"] and not c["text"].startswith("---") for c in chunks)
    assert chunks[0]["metadata"]["doc_id"] == "T-DOC"
    assert chunks[0]["metadata"]["standards"] == ["IEC 1", "IEC 2"]


def test_section_ids_and_intro_id():
    chunks = build_chunks(SAMPLE, "sample.md")
    assert [c["metadata"]["section_id"] for c in chunks] == ["T-DOC-intro", "TD-01", "TD-02"]
    assert [c["metadata"]["section_title"] for c in chunks] == ["Test Document", "First section", "Second section"]


def test_heading_path_is_prepended():
    chunks = build_chunks(SAMPLE, "sample.md")
    assert chunks[1]["text"].startswith("Test Document > TD-01 · First section\n\n")
    assert chunks[0]["text"].startswith("Test Document\n\nIntro paragraph.")


def test_heading_inside_code_fence_is_not_a_heading():
    parts = chunk_markdown("## A-01 · Sec\n```\n# comment\n```\ntext")
    assert len(parts) == 1 and "# comment" in parts[0]["text"]


def test_unnumbered_section_heading_fails_loudly():
    with pytest.raises(ValueError):
        build_chunks("---\ndoc_id: X\n---\n# T\n## No id here\ntext", "x.md")


def test_same_input_gives_same_ids_and_source_changes_them():
    a = [c["chunk_id"] for c in build_chunks(SAMPLE, "sample.md")]
    assert a == [c["chunk_id"] for c in build_chunks(SAMPLE, "sample.md")]
    assert set(a).isdisjoint(c["chunk_id"] for c in build_chunks(SAMPLE, "other.md"))


def test_corpus_one_chunk_per_section_plus_intro(corpus_chunks):
    files = sorted(CORPUS_DIR.glob("*.md"))
    n_sections = sum(len(re.findall(r"(?m)^## ", f.read_text(encoding="utf-8"))) for f in files)
    assert len(corpus_chunks) == n_sections + len(files)


def test_corpus_chunks_never_span_sections(corpus_chunks):
    for c in corpus_chunks:
        body = c["text"].split("\n\n", 1)[1]
        assert not re.search(r"(?m)^#{1,6} ", body), c["metadata"]["section_id"]


def test_corpus_metadata_shape(corpus_chunks):
    for c in corpus_chunks:
        md = c["metadata"]
        assert set(md) == METADATA_KEYS
        assert md["chunk_id"] == c["chunk_id"]
        assert all(isinstance(s, str) for s in md["standards"])


def test_every_golden_section_exists_as_a_chunk(corpus_chunks):
    chunk_sections = {(c["metadata"]["source"], c["metadata"]["section_id"]) for c in corpus_chunks}
    sections_only = {sid for _, sid in chunk_sections}
    for line in GOLDEN.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        item = json.loads(line)
        for sid in item["section_id"]:
            assert sid in sections_only, (item["id"], sid)
