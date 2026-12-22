"""Offline tests for the eval run store and the dashboard server (temp SQLite, fake runner; no API or Qdrant)."""

import http.client
import json
import sqlite3
import threading
from http.server import ThreadingHTTPServer

import pytest

from dashboard import server
from evals import retrieval_eval as ev
from evals import run_store


def make_rec(mode="hybrid", order=("NSI-01", "MV-NSI-intro", "TRI-01")):
    payloads = {s: {"section_id": s, "source": f"{s[:3]}.md", "section_title": s, "chunk_id": s} for s in order}
    ranked = [{"payload": payloads[s], "score": 1.0 / i, "dense": (i, 0.5), "bm25": None} for i, s in enumerate(order, 1)]
    items = [{"id": "GS-001", "question": "cmax?", "section_id": ["NSI-01"], "source": ["NSI.md"], "difficulty": "easy"}]
    return ev.build_record(mode, items, [ranked])


def test_store_save_list_get_delete(tmp_path):
    db = tmp_path / "runs.db"
    first = run_store.save_run(make_rec(), note="baseline", path=db)
    rec2 = make_rec("fusion", ("MV-NSI-intro", "NSI-01", "TRI-01"))
    rec2["meta"]["run_at"] = "2099-01-01 00:00:00"
    second = run_store.save_run(rec2, note="new prompt", path=db)
    runs = run_store.list_runs(db)
    assert [r["id"] for r in runs] == [second, first]                  # newest first
    assert runs[0]["note"] == "new prompt" and runs[0]["summary"]["section"]["hit"][0] == 0.0
    assert run_store.get_run(first, db)["meta"]["note"] == "baseline"
    assert run_store.delete_run(first, db) and run_store.get_run(first, db) is None


def test_import_reports_skips_duplicates_and_deletes_only_imported(tmp_path):
    results, db = tmp_path / "results", tmp_path / "runs.db"
    results.mkdir()
    (results / "retrieval_hybrid_x.json").write_text(json.dumps(make_rec()), encoding="utf-8")
    (results / "retrieval_hybrid_x.md").write_text("# report", encoding="utf-8")
    (results / "answers_x.md").write_text("# answers", encoding="utf-8")
    out = run_store.import_reports(results, path=db)
    assert out[0][0] == "retrieval_hybrid_x.json" and out[0][1] is not None
    assert run_store.import_reports(results, path=db, delete=True) == [("retrieval_hybrid_x.json", None)]
    assert sorted(p.name for p in results.iterdir()) == ["answers_x.md"]
    assert len(run_store.list_runs(db)) == 1


def test_connect_adds_observation_columns_to_an_old_store(tmp_path):
    db = tmp_path / "old.db"
    con = sqlite3.connect(db)                       # the schema before observations existed
    con.execute("CREATE TABLE runs (id INTEGER PRIMARY KEY AUTOINCREMENT, run_at TEXT NOT NULL, mode TEXT NOT NULL, "
                "note TEXT NOT NULL DEFAULT '', golden_version TEXT, golden_sha TEXT, questions INTEGER, summary TEXT NOT NULL, "
                "record TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'eval', UNIQUE (run_at, mode))")
    rec = make_rec()
    con.execute("INSERT INTO runs (run_at, mode, summary, record) VALUES (?, ?, ?, ?)",
                (rec["meta"]["run_at"], "hybrid", json.dumps({"summary": rec["summary"]}), json.dumps(rec)))
    con.commit()
    con.close()
    run = run_store.list_runs(db)[0]
    assert (run["observation"], run["verdict"]) == ("", "")
    assert run_store.set_observation(run["id"], " intro chunk wins ", "kept", db)
    meta = run_store.get_run(run["id"], db)["meta"]
    assert (meta["observation"], meta["verdict"]) == ("intro chunk wins", "kept")


def test_set_observation_rejects_bad_input(tmp_path):
    db = tmp_path / "runs.db"
    run_id = run_store.save_run(make_rec(), path=db)
    with pytest.raises(ValueError):
        run_store.set_observation(run_id, "x", "great", db)
    with pytest.raises(ValueError):
        run_store.set_observation(run_id, "x" * (run_store.MAX_OBSERVATION + 1), "kept", db)
    assert not run_store.set_observation(999, "x", "kept", db)
    assert run_store.set_observation(run_id, "", "", db)          # clearing is allowed


def test_backfill_tags_runs_by_matching_frozen_golden_sets(tmp_path):
    db, golden = tmp_path / "runs.db", tmp_path / "golden_sets"
    golden.mkdir()
    (golden / "golden_set_v1.jsonl").write_text(
        json.dumps({"id": "GS-001", "question": "cmax?", "section_id": ["NSI-01"]}) + "\n", encoding="utf-8")
    untagged = make_rec()
    untagged["meta"]["golden_version"] = None                   # like runs imported from before versioning
    matching = run_store.save_run(untagged, path=db)
    older = make_rec("dense")
    older["meta"]["golden_version"] = None
    older["items"][0]["question"] = "an earlier wording?"
    older_id = run_store.save_run(older, path=db)
    tagged = make_rec("fusion")
    tagged["meta"]["golden_version"] = "v3"
    tagged_id = run_store.save_run(tagged, path=db)
    recorded = run_store.save_recorded_run("rerank", "2026-12-20 19:14:00", None, 20,
                                           {"section": {"hit": [0.9, None, None]}}, "hurt hard questions", "removed", db)
    assert run_store.backfill_golden_versions(golden, db) == {matching: "v1", older_id: run_store.BEFORE_V1}
    versions = {r["id"]: r["golden_version"] for r in run_store.list_runs(db)}
    assert versions[tagged_id] == "v3" and versions[recorded] is None
    assert run_store.backfill_golden_versions(golden, db) == {}       # idempotent


def test_recorded_run_has_headline_numbers_only(tmp_path):
    db = tmp_path / "runs.db"
    run_id = run_store.save_recorded_run("rerank", "2026-12-20 19:14:00", "v1", 20,
                                         {"section": {"hit": [0.9, None, None], "recall": [None, 0.9, 0.9]}},
                                         "CAR-06 rank 2 -> 8", "removed", db)
    run = run_store.list_runs(db)[0]
    assert (run["source"], run["verdict"], run["observation"]) == ("recorded", "removed", "CAR-06 rank 2 -> 8")
    assert run["summary"]["section"]["recall"][1] == 0.9
    assert run_store.get_run(run_id, db)["items"] == []


class FakeRunner:
    def __init__(self):
        self.started = []

    def start(self, mode, note):
        self.started.append((mode, note))
        return len(self.started) == 1

    def status(self):
        return {"running": bool(self.started), "log": []}


@pytest.fixture
def live(tmp_path):
    db = tmp_path / "runs.db"
    run_store.save_run(make_rec(), note="baseline", path=db)
    runner = FakeRunner()
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(db=db, runner=runner, port=0))
    port = httpd.server_address[1]
    httpd.RequestHandlerClass = server.make_handler(db=db, runner=runner, port=port)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    def call(method, path, body=None, host=None, ctype="application/json"):
        conn = http.client.HTTPConnection("127.0.0.1", port)
        headers = {"Host": host or f"127.0.0.1:{port}"}
        if body is not None:
            headers["Content-Type"] = ctype
        conn.request(method, path, body=json.dumps(body) if body is not None else None, headers=headers)
        res = conn.getresponse()
        data = res.read()
        return res.status, (json.loads(data) if res.getheader("Content-Type", "").startswith("application/json") else data)

    yield call, runner
    httpd.shutdown()


def test_api_serves_page_runs_watch_and_details(live):
    call, _ = live
    status, page = call("GET", "/")
    assert status == 200 and b"Retrieval experiment journal" in page
    assert b'id="metric-bar"' in page and b'data-view="golden"' in page          # metric settings + golden set view
    status, js = call("GET", "/app.js")
    assert status == 200 and all(word in js for word in (b"Hit rate", b"Recall", b"Precision", b"RRF score"))
    status, runs = call("GET", "/api/runs")
    assert status == 200 and runs[0]["note"] == "baseline"
    status, watch = call("GET", "/api/watch")
    assert watch[0]["ranks"]["GS-001"] == {"NSI-01": 1}
    assert call("GET", f"/api/runs/{runs[0]['id']}")[1]["items"][0]["id"] == "GS-001"
    assert call("GET", "/api/runs/999")[0] == 404
    assert call("GET", "/api/meta")[1]["golden_version"] == ev.GOLDEN_VERSION


def test_api_run_validates_input_and_runs_one_at_a_time(live):
    call, runner = live
    assert call("POST", "/api/run", {"mode": "rm -rf", "note": ""})[0] == 400
    assert call("POST", "/api/run", {"mode": "hybrid", "note": "x" * 300})[0] == 400
    assert call("POST", "/api/run", {"mode": "hybrid"}, ctype="text/plain")[0] == 415
    assert call("POST", "/api/run", {"mode": "fusion", "note": " new prompt "})[0] == 202
    assert call("POST", "/api/run", {"mode": "hybrid", "note": ""})[0] == 409
    assert runner.started[0] == ("fusion", "new prompt")


def test_api_patch_saves_observation_and_validates(live):
    call, _ = live
    run_id = call("GET", "/api/runs")[1][0]["id"]
    status, meta = call("PATCH", f"/api/runs/{run_id}", {"observation": "GS-015 moved up", "verdict": "testing"})
    assert status == 200 and (meta["observation"], meta["verdict"]) == ("GS-015 moved up", "testing")
    assert call("GET", "/api/runs")[1][0]["verdict"] == "testing"
    assert call("PATCH", f"/api/runs/{run_id}", {"observation": "x", "verdict": "great"})[0] == 400
    assert call("PATCH", f"/api/runs/{run_id}", {"observation": "x" * 2000, "verdict": "kept"})[0] == 400
    assert call("PATCH", f"/api/runs/{run_id}", {"verdict": "kept"}, ctype="text/plain")[0] == 415
    assert call("PATCH", f"/api/runs/{run_id}", ["kept"])[0] == 400
    assert call("PATCH", "/api/runs/999", {"observation": "", "verdict": ""})[0] == 404
    assert call("PATCH", f"/api/runs/{run_id}", {"verdict": "kept"}, host="evil.example:80")[0] == 403


def test_api_rejects_other_hosts_and_deletes_runs(live):
    call, _ = live
    assert call("GET", "/api/runs", host="evil.example:80")[0] == 403
    run_id = call("GET", "/api/runs")[1][0]["id"]
    assert call("DELETE", f"/api/runs/{run_id}")[0] == 200
    assert call("GET", "/api/runs")[1] == []
