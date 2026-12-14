"""MP2 RAG: ask questions about the MV calculation specs from the terminal.

Runs the whole pipeline: checks .env, ingests the corpus on request
(parse -> chunk -> embed -> store in Qdrant), then answers with hybrid retrieval
(dense + BM25, RRF) and a grounded gpt-4o-mini answer with citations.

Run from demo/ingestion-pipeline with the virtual environment active:
    python mp2_rag.py --ingest                # first time: build the vector store from docs/
    python mp2_rag.py                         # prompt loop; blank line, exit or quit ends it
    python mp2_rag.py "How is Ik3max calculated?"
    python mp2_rag.py --show-context "..."    # also print the retrieved chunks
    python mp2_rag.py --json "..."            # raw result dict
    python mp2_rag.py --k 5 "..."             # number of chunks given to the LLM (default 3)
    python mp2_rag.py --validate              # validation harness: golden set + predefined questions
    python mp2_rag.py --validate golden       # only the golden set (or: predefined)

Only one process can open qdrant_data/ at a time: close the notebook kernel first.
"""

import argparse
import json
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
REQUIRED_ENV = ("OPENAI_API_KEY", "OPENAI_BASE_URL")
EXIT_WORDS = {"", "exit", "quit", "q"}
RULE = "─" * 72
QUESTION_SETS = {
    "golden": HERE / "evals" / "golden_set.jsonl",
    "predefined": HERE / "evals" / "predefined_questions.jsonl",
}


def check_env():
    """Load this folder's .env and return the names of required variables that are missing."""
    load_dotenv(HERE / ".env")
    return [name for name in REQUIRED_ENV if not os.getenv(name)]


def ingest():
    """Build the vector store from scratch: parse docs/*.md -> chunk -> embed -> Qdrant.

    Embeds first and only then replaces the collection, so a failed API call leaves the
    old index in place. Recreating the collection means chunks removed from the docs
    do not stay behind as stale points. Returns the number of points stored.
    """
    from collections import Counter

    from src.embedding.embedding import MODEL, embed_texts
    from src.ingest import CORPUS_DIR, load_chunks
    from src.vector_store.store import COLLECTION, DEFAULT_PATH, count, ensure_collection, get_client, upsert_chunks

    chunks = load_chunks()
    per_file = Counter(c["metadata"]["source"] for c in chunks)
    print(f"Parsed {len(per_file)} Markdown files from {CORPUS_DIR.relative_to(HERE)}/ -> {len(chunks)} chunks")
    for name, n in sorted(per_file.items()):
        print(f"  {n:>3}  {name}")

    print(f"Embedding {len(chunks)} chunks with {MODEL} …")
    vectors = embed_texts([c["text"] for c in chunks])

    client = get_client()
    try:
        if client.collection_exists(COLLECTION):
            client.delete_collection(COLLECTION)
        ensure_collection(client)
        upsert_chunks(client, chunks, vectors)
        stored = count(client)
    finally:
        client.close()
    print(f"Stored {stored} points ({len(vectors[0])}-dim vectors) in Qdrant collection "
          f"'{COLLECTION}' at {DEFAULT_PATH.relative_to(HERE)}/")
    return stored


def index_count():
    """Points in the collection (0 if it does not exist yet)."""
    from src.vector_store.store import COLLECTION, count, get_client

    client = get_client()
    try:
        return count(client) if client.collection_exists(COLLECTION) else 0
    finally:
        client.close()   # answer() opens its own client; Qdrant local allows one at a time


def ask(question, k, *, retriever=None, llm=None):
    """answer() plus the retrieved chunk payloads (with text) for --show-context."""
    from src.answer import answer, retrieve

    seen = {}

    def capture(q, k):
        seen["context"] = (retriever or retrieve)(q, k)
        return seen["context"]

    result = answer(question, k, retriever=capture, llm=llm)
    return result, seen.get("context", [])


def format_result(result, context=(), show_context=False):
    lines = [RULE, result["answer"] or "(no answer)", ""]

    lines.append("Sources:")
    for i, c in enumerate(result["citations"], 1):
        lines.append(f"  [{i}] {c['section_id']} · {c['source']}")
    if not result["citations"]:
        lines.append("  (none cited)")
    if result["invalid_citations"]:
        lines.append(f"  ! cited chunks that were not retrieved (ignored): {', '.join(result['invalid_citations'])}")

    lines.append(f"Missing information: {result['missing_information'] or '—'}")
    if result["parse_error"]:
        lines.append(f"! LLM output problem: {result['parse_error']}")

    if show_context:
        lines += ["", f"Retrieved chunks (hybrid top {len(context)}):"]
        for i, p in enumerate(context, 1):
            text = " ".join(p.get("text", "").split())
            lines.append(f"  {i}. {p['section_id']} · {p['source']} · {p['chunk_id']}")
            lines.append(f"     {text[:300]}{'…' if len(text) > 300 else ''}")

    lines.append(f"({len(result['context'])} chunks · {result['latency_ms']} ms · "
                 f"{result['prompt_tokens']} → {result['completion_tokens']} tokens)")
    lines.append(RULE)
    return "\n".join(lines)


def answer_and_print(question, args):
    result, context = ask(question, args.k)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(format_result(result, context, args.show_context))


def prompt_loop(args):
    print("Ask a question about the MV calculation specs (blank line, exit or quit to stop).")
    while True:
        try:
            question = input("\nQuestion> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if question.lower() in EXIT_WORDS:
            return
        try:
            answer_and_print(question, args)
        except KeyboardInterrupt:
            print("\n(cancelled)")
        except Exception as e:   # one failed call (API or proxy hiccup) should not end the session
            print(f"! Could not answer: {type(e).__name__}: {e}\n  Try the question again.")


def validate(which="all"):
    """Run the validation harness (evals/validate.py) on the golden set, the predefined questions, or both."""
    from evals.validate import validate_against

    names = list(QUESTION_SETS) if which == "all" else [which]
    for name in names:
        print(f"\n{RULE}\n  {name.upper()} QUESTIONS · {QUESTION_SETS[name].name}\n{RULE}")
        validate_against(QUESTION_SETS[name])


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("question", nargs="*", help="question to answer; omit it to start the prompt loop")
    parser.add_argument("--k", type=int, default=3, help="chunks given to the LLM (default 3)")
    parser.add_argument("--show-context", action="store_true", help="also print the retrieved chunks")
    parser.add_argument("--json", action="store_true", help="print the raw result dict as JSON")
    parser.add_argument("--ingest", action="store_true", help="build the vector store from docs/ (from scratch), then exit")
    parser.add_argument("--validate", nargs="?", const="all", choices=["all", *QUESTION_SETS],
                        help="run the validation harness on: all (default), golden or predefined")
    return parser.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    missing = check_env()
    if missing:
        sys.exit(f"Missing {', '.join(missing)} in {HERE / '.env'}.\n"
                 f"Copy .env.example to .env and fill it in.")

    try:
        if args.ingest:
            ingest()
            return
        points = index_count()
        if points == 0:
            sys.exit("The vector store is empty. Build it first:\n    python mp2_rag.py --ingest")
        from src.answer import _resources
        _resources()   # open Qdrant and build the BM25 index now, so a lock error shows before the first question
    except RuntimeError as e:
        if "already accessed" in str(e):
            sys.exit("qdrant_data/ is in use by another process (usually the notebook kernel).\n"
                     "Restart or shut down that kernel, then run this again.")
        raise
    print(f"Index ready: {points} chunks · hybrid retrieval (dense + BM25, RRF) · top {args.k} to gpt-4o-mini")

    if args.validate:
        validate(args.validate)
        return

    question = " ".join(args.question).strip()
    if question:
        answer_and_print(question, args)
    else:
        prompt_loop(args)


if __name__ == "__main__":
    main()
