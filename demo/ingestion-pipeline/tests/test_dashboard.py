"""Offline tests for the eval run store and the dashboard server (temp SQLite, fake runner; no API or Qdrant)."""

import http.client
import json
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
    assert status == 200 and b"Retrieval eval bench" in page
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


def test_api_rejects_other_hosts_and_deletes_runs(live):
    call, _ = live
    assert call("GET", "/api/runs", host="evil.example:80")[0] == 403
    run_id = call("GET", "/api/runs")[1][0]["id"]
    assert call("DELETE", f"/api/runs/{run_id}")[0] == 200
    assert call("GET", "/api/runs")[1] == []
