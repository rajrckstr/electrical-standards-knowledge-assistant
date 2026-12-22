"""Eval dashboard: a local web page over evals/eval_runs.db, with a button to run new evals.

Run from demo/ingestion-pipeline (standard library only, no extra install):
    python -m dashboard.server                # opens http://127.0.0.1:8765
    python -m dashboard.server --port 9000 --no-browser

The Run button starts `python -m evals.retrieval_eval --mode <technique> --note <note>` as a
subprocess, so this server never opens Qdrant itself. PATCH /api/runs/<id> saves your
observation and verdict for a run (stored in eval_runs.db). Close the notebook kernel first:
local Qdrant allows one process at a time, and the run log shows the lock error if not.
Only listens on 127.0.0.1 and only answers requests addressed to that host.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import threading
import webbrowser
from collections import deque
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from evals import retrieval_eval as ev
from evals import run_store

HERE = Path(__file__).resolve().parent
PROJECT_DIR = HERE.parent
STATIC = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"), "/style.css": ("style.css", "text/css")}
MAX_NOTE = 200
LOCK_HINT = ("Qdrant's folder is open in another process (usually the notebook kernel). "
             "Shut down that kernel, then run again.")


class EvalRunner:
    """Runs one retrieval eval at a time as a subprocess and keeps its log."""

    def __init__(self, cwd=PROJECT_DIR):
        self.cwd = cwd
        self.lock = threading.Lock()
        self.state = {"running": False, "mode": None, "note": "", "started_at": None, "finished_at": None,
                      "returncode": None, "run_id": None, "hint": None}
        self.log = deque(maxlen=400)

    def start(self, mode, note):
        with self.lock:
            if self.state["running"]:
                return False
            self.log.clear()
            self.state.update({"running": True, "mode": mode, "note": note, "finished_at": None, "returncode": None,
                               "run_id": None, "hint": None, "started_at": datetime.now().strftime("%H:%M:%S")})
        threading.Thread(target=self._run, args=(mode, note), daemon=True).start()
        return True

    def _run(self, mode, note):
        cmd = [sys.executable, "-m", "evals.retrieval_eval", "--mode", mode, "--note", note]
        try:
            proc = subprocess.Popen(cmd, cwd=self.cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                    env={**os.environ, "PYTHONUNBUFFERED": "1"})
            for line in proc.stdout:
                self.log.append(line.rstrip("\n"))
            code = proc.wait()
        except OSError as e:
            self.log.append(f"Could not start the eval: {e}")
            code = -1
        text = "\n".join(self.log)
        found = re.search(r"Saved as run #(\d+)", text)
        with self.lock:
            self.state.update({"running": False, "returncode": code, "finished_at": datetime.now().strftime("%H:%M:%S"),
                               "run_id": int(found.group(1)) if found else None,
                               "hint": LOCK_HINT if "already accessed" in text else None})

    def status(self):
        with self.lock:
            return {**self.state, "log": list(self.log)}


def watch_grid(runs, db=None):
    """Watch-list ranks for every run: [{id, mode, run_at, note, ranks: {qid: {section: rank}}}]."""
    out = []
    for r in runs:
        rec = run_store.get_run(r["id"], db)
        ranks = {it["id"]: ev.expected_ranks(it) for it in rec["items"] if it["id"] in ev.WATCH_IDS}
        expected = {it["id"]: it["expected_sections"] for it in rec["items"] if it["id"] in ev.WATCH_IDS}
        out.append({"id": r["id"], "mode": r["mode"], "run_at": r["run_at"], "note": r["note"],
                    "golden_version": r["golden_version"], "ranks": ranks, "expected": expected})
    return out


def make_handler(db=None, runner=None, port=8765):
    runner = runner or EvalRunner()
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):      # keep the terminal quiet
            pass

        def _send(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", f"{ctype}; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)

        def _host_ok(self):
            if self.headers.get("Host") in allowed_hosts:
                return True
            self._send(403, {"error": "This dashboard only answers requests to 127.0.0.1 or localhost."})
            return False

        def do_GET(self):
            if not self._host_ok():
                return
            path = self.path.split("?")[0]
            if path in STATIC:
                name, ctype = STATIC[path]
                return self._send(200, (HERE / name).read_bytes(), ctype)
            if path == "/api/meta":
                return self._send(200, {"modes": list(ev.MODES), "ks": list(ev.KS), "watch_ids": list(ev.WATCH_IDS),
                                        "golden_version": ev.GOLDEN_VERSION, "golden_sha": ev.golden_fingerprint(),
                                        "verdicts": list(run_store.VERDICTS),
                                        "max_observation": run_store.MAX_OBSERVATION})
            if path == "/api/runs":
                return self._send(200, run_store.list_runs(db))
            if path == "/api/watch":
                return self._send(200, watch_grid(run_store.list_runs(db), db))
            if path == "/api/status":
                return self._send(200, runner.status())
            m = re.fullmatch(r"/api/runs/(\d+)", path)
            if m:
                rec = run_store.get_run(int(m.group(1)), db)
                return self._send(200, rec) if rec else self._send(404, {"error": f"No run #{m.group(1)}."})
            self._send(404, {"error": "Not found."})

        def _json_body(self):
            """The request's JSON object, or None after sending the error response."""
            if self.headers.get("Content-Type", "").split(";")[0] != "application/json":
                self._send(415, {"error": "Send JSON."})
                return None
            try:
                body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            except json.JSONDecodeError:
                body = None
            if not isinstance(body, dict):
                self._send(400, {"error": "Send a valid JSON object."})
                return None
            return body

        def do_PATCH(self):
            if not self._host_ok():
                return
            m = re.fullmatch(r"/api/runs/(\d+)", self.path)
            if not m:
                return self._send(404, {"error": "Not found."})
            body = self._json_body()
            if body is None:
                return
            try:
                found = run_store.set_observation(int(m.group(1)), body.get("observation", ""),
                                                  body.get("verdict", ""), db)
            except ValueError as e:
                return self._send(400, {"error": str(e)})
            if not found:
                return self._send(404, {"error": f"No run #{m.group(1)}."})
            self._send(200, run_store.get_run(int(m.group(1)), db)["meta"])

        def do_POST(self):
            if not self._host_ok():
                return
            if self.path != "/api/run":
                return self._send(404, {"error": "Not found."})
            body = self._json_body()
            if body is None:
                return
            mode, note = body.get("mode"), str(body.get("note", "")).strip()
            if mode not in ev.MODES:
                return self._send(400, {"error": f"Technique must be one of: {', '.join(ev.MODES)}."})
            if len(note) > MAX_NOTE:
                return self._send(400, {"error": f"Keep the note under {MAX_NOTE} characters."})
            if not runner.start(mode, note):
                return self._send(409, {"error": "An eval is already running. Wait for it to finish."})
            self._send(202, runner.status())

        def do_DELETE(self):
            if not self._host_ok():
                return
            m = re.fullmatch(r"/api/runs/(\d+)", self.path)
            if not m:
                return self._send(404, {"error": "Not found."})
            if run_store.delete_run(int(m.group(1)), db):
                return self._send(200, {"deleted": int(m.group(1))})
            self._send(404, {"error": f"No run #{m.group(1)}."})

    return Handler


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true", help="don't open the browser")
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(port=args.port))
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Eval dashboard at {url}  (Ctrl+C to stop)\nRuns: {run_store.DB_PATH}")
    if not args.no_browser:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
