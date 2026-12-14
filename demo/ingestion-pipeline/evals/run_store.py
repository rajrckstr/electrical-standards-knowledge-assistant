"""Eval run store: every retrieval eval run in one SQLite file (evals/eval_runs.db).

Replaces the per-run .md + .json files in evals/results/. One row per run holds the
headline columns used by the dashboard's runs table, plus the full build_record()
output as JSON, so any old Markdown report can be rebuilt (retrieval_eval --report).

    python -m evals.run_store --list
    python -m evals.run_store --import evals/results            # import old .json reports
    python -m evals.run_store --import evals/results --delete   # ...then delete each imported .json and its .md
"""

import argparse
import json
import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "eval_runs.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at         TEXT NOT NULL,
    mode           TEXT NOT NULL,
    note           TEXT NOT NULL DEFAULT '',
    golden_version TEXT,
    golden_sha     TEXT,
    questions      INTEGER,
    summary        TEXT NOT NULL,           -- JSON: {"summary": ..., "precision_max": ...}
    record         TEXT NOT NULL,           -- JSON: full build_record() output
    source         TEXT NOT NULL DEFAULT 'eval',   -- 'eval', or the imported file name
    UNIQUE (run_at, mode)
)
"""


def connect(path=None):
    con = sqlite3.connect(path or DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute(SCHEMA)
    return con


def save_run(rec, note="", source="eval", path=None):
    """Store one build_record() result. Returns the new run id."""
    meta = rec["meta"]
    rec = {**rec, "meta": {**meta, "note": note}}
    with connect(path) as con:
        cur = con.execute(
            "INSERT INTO runs (run_at, mode, note, golden_version, golden_sha, questions, summary, record, source) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (meta["run_at"], meta["mode"], note, meta.get("golden_version"), meta.get("golden_sha"), meta.get("questions"),
             json.dumps({"summary": rec["summary"], "precision_max": rec.get("precision_max")}),
             json.dumps(rec, ensure_ascii=False), source))
        return cur.lastrowid


def _row(r):
    s = json.loads(r["summary"])
    return {"id": r["id"], "run_at": r["run_at"], "mode": r["mode"], "note": r["note"],
            "golden_version": r["golden_version"], "golden_sha": r["golden_sha"], "questions": r["questions"],
            "summary": s["summary"], "precision_max": s.get("precision_max"), "source": r["source"]}


def list_runs(path=None):
    """All runs, newest first, without the per-question data."""
    with connect(path) as con:
        return [_row(r) for r in con.execute(
            "SELECT id, run_at, mode, note, golden_version, golden_sha, questions, summary, source "
            "FROM runs ORDER BY run_at DESC, id DESC")]


def get_run(run_id, path=None):
    """The full record of one run (meta gains run_id and note), or None."""
    with connect(path) as con:
        r = con.execute("SELECT id, note, record FROM runs WHERE id = ?", (int(run_id),)).fetchone()
    if r is None:
        return None
    rec = json.loads(r["record"])
    rec["meta"].update({"run_id": r["id"], "note": r["note"]})
    return rec


def delete_run(run_id, path=None):
    with connect(path) as con:
        return con.execute("DELETE FROM runs WHERE id = ?", (int(run_id),)).rowcount == 1


def import_reports(results_dir, path=None, delete=False):
    """Import retrieval*.json reports. Returns [(file name, run id or None if already stored)].

    With delete=True, each .json whose run is in the store (new or already imported) is
    deleted together with its .md twin; other files are never touched.
    """
    out = []
    reports = [(f, json.loads(f.read_text(encoding="utf-8"))) for f in Path(results_dir).glob("retrieval*.json")]
    for f, rec in sorted(reports, key=lambda fr: fr[1]["meta"]["run_at"]):   # oldest first, so run ids follow time
        try:
            run_id = save_run(rec, note="imported", source=f.name, path=path)
        except sqlite3.IntegrityError:      # same run_at + mode already stored
            run_id = None
        out.append((f.name, run_id))
        if delete:
            f.unlink()
            md = f.with_suffix(".md")
            if md.exists():
                md.unlink()
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--list", action="store_true", help="list stored runs")
    parser.add_argument("--import", dest="import_dir", metavar="DIR", help="import retrieval*.json reports from DIR")
    parser.add_argument("--delete", action="store_true", help="with --import: delete each imported .json and its .md")
    args = parser.parse_args()
    if args.import_dir:
        for name, run_id in import_reports(args.import_dir, delete=args.delete):
            print(f"  {name:<45} {'run #' + str(run_id) if run_id else 'already stored'}" + ("  (deleted)" if args.delete else ""))
    if args.list or not args.import_dir:
        for r in list_runs():
            print(f"  #{r['id']:<4} {r['run_at']}  {r['mode']:<7} {r['golden_version'] or '–':<4} {r['note']}")
    print(f"Store: {DB_PATH}")


if __name__ == "__main__":
    main()
