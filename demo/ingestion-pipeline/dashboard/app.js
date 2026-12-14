// Retrieval eval bench: reads /api/* from dashboard/server.py. No dependencies.

const state = { meta: null, runs: [], watch: [], a: null, b: null, recs: {}, q: null, showOld: false, polling: null };

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (v) => (v == null ? "–" : `${Math.round(v * 100)}%`);
const runById = (id) => state.runs.find((r) => r.id === id);
const isCurrent = (r) => r && r.golden_sha === state.meta.golden_sha;
const visibleRuns = () => state.runs.filter((r) => state.showOld || isCurrent(r));
const shortTime = (t) => t.slice(5, 16);
const runLabel = (r) => `#${r.id} ${r.mode}, ${shortTime(r.run_at)}${r.note && r.note !== "imported" ? ": " + r.note : ""}`;
const k1 = () => state.meta.ks.indexOf(1);
const k3 = () => state.meta.ks.indexOf(3);

// The four numbers, in plain words. `get` reads one run's summary row.
const SCORES = [
  { name: "Right section ranked first", get: (r) => r.summary.section.hit?.[k1()], show: (v, r) => `${Math.round(v * r.questions)} <small>of ${r.questions}</small>` },
  { name: "Expected sections in top 3", get: (r) => r.summary.section.recall?.[k3()], show: pct },
  { name: "Top-3 chunks that are relevant", get: (r) => r.summary.section.precision?.[k3()], show: pct, ceiling: true },
  { name: "Expected files in top 3", get: (r) => r.summary.file.recall?.[k3()], show: pct },
];

async function api(path, options) {
  const res = await fetch(path, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error || `Request failed (${res.status}).`);
  return body;
}

async function record(id) {
  if (id == null) return null;
  if (!state.recs[id]) state.recs[id] = await api(`/api/runs/${id}`);
  return state.recs[id];
}

// ---------------------------------------------------------------- loading

async function load() {
  state.meta = await api("/api/meta");
  $("run-mode").innerHTML = state.meta.modes.map((m) => `<option>${esc(m)}</option>`).join("");
  $("run-mode").value = state.meta.modes.includes("fusion") ? "fusion" : state.meta.modes[0];
  await reloadRuns();
  const status = await api("/api/status");
  if (status.running) { showStatus(status); poll(); }
}

async function reloadRuns(preferred) {
  [state.runs, state.watch] = await Promise.all([api("/api/runs"), api("/api/watch")]);
  const current = state.runs.filter(isCurrent);
  const n = current[0]?.questions ?? "?";
  $("golden-line").textContent =
    `Golden set ${state.meta.golden_version}, ${n} questions. ${current.length} runs on this golden set, ${state.runs.length - current.length} on older ones.`;
  chooseDefaults(preferred);
  renderAll();
}

// To = newest run; From = the run to compare it with (see below).
function chooseDefaults(preferred) {
  const pool = visibleRuns().length ? visibleRuns() : state.runs;
  const ids = pool.map((r) => r.id);
  if (preferred) { state.b = preferred.b; state.a = preferred.a; }
  if (!ids.includes(state.b)) state.b = ids[0] ?? null;
  if (!ids.includes(state.a) || state.a === state.b) {
    const to = runById(state.b);
    // Prefer the newest run of another technique, so two identical reruns are not the default pair.
    state.a = pool.find((r) => r.id !== state.b && r.mode !== to?.mode)?.id ?? pool.find((r) => r.id !== state.b)?.id ?? null;
  }
}

async function renderAll() {
  renderScoreboard();
  renderPickers();
  renderRuns();
  renderWatch();
  await renderMoved();
  await renderDrill();
}

// ---------------------------------------------------------------- scoreboard

function renderScoreboard() {
  const current = state.runs.filter(isCurrent);
  const cols = state.meta.modes.map((m) => current.find((r) => r.mode === m)).filter(Boolean);
  if (!cols.length) {
    $("score-hint").textContent = "";
    $("scoreboard").innerHTML = `<tr><td class="empty">No runs on golden set ${esc(state.meta.golden_version)} yet. Pick a technique above and run an eval.</td></tr>`;
    return;
  }
  $("score-hint").textContent = `Latest run of each technique on golden set ${state.meta.golden_version}. Higher is better.`;
  const head = `<thead><tr><th></th>${cols.map((r) => `<th class="tech">${esc(r.mode)}<small>run #${r.id}, ${esc(shortTime(r.run_at))}</small></th>`).join("")}</tr></thead>`;
  const body = SCORES.map((s) => {
    const vals = cols.map((r) => s.get(r));
    const known = vals.filter((v) => v != null);
    const top = Math.max(...known);
    const showBest = cols.length > 1 && known.some((v) => Math.abs(v - top) >= 0.005);
    const ceiling = s.ceiling ? cols[0].precision_max?.section?.[k3()] : null;
    const label = `${s.name}${ceiling != null ? `<small>best possible: ${pct(ceiling)}</small>` : ""}`;
    const cells = cols.map((r, i) => {
      const v = vals[i];
      const best = showBest && v != null && Math.abs(v - top) < 0.005;
      return `<td class="${best ? "best" : ""}">${v == null ? "–" : s.show(v, r)}</td>`;
    }).join("");
    return `<tr><th scope="row">${label}</th>${cells}</tr>`;
  }).join("");
  $("scoreboard").innerHTML = head + `<tbody>${body}</tbody>`;
}

// ---------------------------------------------------------------- what moved

function renderPickers() {
  const options = visibleRuns().map((r) => `<option value="${r.id}">${esc(runLabel(r))}</option>`).join("");
  for (const [id, sel] of [["pick-a", state.a], ["pick-b", state.b]]) {
    $(id).innerHTML = options || "<option>No runs yet</option>";
    if (sel != null) $(id).value = sel;
  }
}

function expectedRanks(item) {
  const out = {};
  for (const r of item.top.concat(item.missed)) if (r.expected) out[r.section_id] = r.rank;
  return out;
}

function describe(a, b) {
  if (b === 1) return "now first";
  if (a <= 3 && b > 3) return "dropped out of the top 3";
  if (a > 3 && b <= 3) return "now in the top 3";
  return b <= 3 ? "still in the top 3" : "still outside the top 3";
}

async function renderMoved() {
  const box = $("moved");
  const A = runById(state.a), B = runById(state.b);
  if (!A || !B) { box.innerHTML = `<p class="empty">Run at least two evals to compare them.</p>`; return; }
  const [ra, rb] = await Promise.all([record(state.a), record(state.b)]);

  const warn = $("golden-warning");
  warn.hidden = A.golden_sha === B.golden_sha;
  warn.textContent = warn.hidden ? "" :
    `These runs used different golden sets (${A.golden_version || "before versioning"} and ${B.golden_version || "before versioning"}), so some changes come from label changes, not retrieval.`;

  const before = Object.fromEntries(ra.items.map((it) => [it.id, expectedRanks(it)]));
  const better = [], worse = [], changedQ = new Set(), newQ = [];
  for (const it of rb.items) {
    if (!before[it.id]) { newQ.push(it.id); continue; }
    const now = expectedRanks(it);
    for (const s of it.expected_sections) {
      const a = before[it.id][s], b = now[s];
      if (a == null || b == null || a === b) continue;
      changedQ.add(it.id);
      (b < a ? better : worse).push({ id: it.id, s, a, b });
    }
  }
  const unchanged = rb.items.length - changedQ.size - newQ.length;
  const list = (rows, cls) => rows.length
    ? `<ul class="moves ${cls}">${rows.map((m) => `<li><strong>${esc(m.id)}</strong><span>${esc(m.s)}</span>
        <span class="ranks">rank ${m.a} → ${m.b}</span><span class="what">${describe(m.a, m.b)}</span></li>`).join("")}</ul>`
    : `<p class="empty">None.</p>`;

  const metricLine = SCORES.map((s) => {
    const a = s.get(A), b = s.get(B);
    if (a == null || b == null) return `<span>${s.name}: ${a == null ? "–" : s.show(a, A)} → ${b == null ? "–" : s.show(b, B)}</span>`;
    const d = b - a, cls = Math.abs(d) < 0.005 ? "" : d > 0 ? "up" : "down";
    return `<span><strong>${s.name}:</strong> ${s.show(a, A).replace(/<[^>]+>/g, "")} → <span class="${cls}">${s.show(b, B).replace(/<[^>]+>/g, "")}</span></span>`;
  }).join("; ");

  box.innerHTML = `
    <p class="moved-summary">${better.length} expected ${better.length === 1 ? "section" : "sections"} moved up, ${worse.length} moved down,
      ${unchanged} ${unchanged === 1 ? "question" : "questions"} unchanged${newQ.length ? `, ${newQ.length} new (${esc(newQ.join(", "))})` : ""}.</p>
    <h3 class="up">Better (${better.length})</h3>${list(better, "better")}
    <h3 class="down">Worse (${worse.length})</h3>${list(worse, "worse")}
    <p class="metric-changes">${metricLine}.</p>`;
}

// ---------------------------------------------------------------- watch list

function rankClass(r) {
  if (r == null) return "";
  if (r === 1) return "r1";
  if (r <= 3) return "r3";
  if (r <= 5) return "r5";
  if (r <= 20) return "r20";
  return "rfar";
}

function renderWatch() {
  const ids = new Set(visibleRuns().map((r) => r.id));
  const runs = state.watch.filter((r) => ids.has(r.id));
  const rows = [];
  for (const qid of state.meta.watch_ids) {
    const sections = new Set();
    runs.forEach((r) => (r.expected[qid] || []).forEach((s) => sections.add(s)));
    sections.forEach((s) => rows.push([qid, s]));
  }
  if (!runs.length || !rows.length) { $("watch").innerHTML = `<tr><td class="empty">No runs with watch-list questions yet.</td></tr>`; return; }
  const head = runs.map((r) => {
    const cls = [r.id === state.a ? "is-a" : "", r.id === state.b ? "is-b" : ""].join(" ");
    return `<th class="run ${cls}" title="${esc(runLabel(runById(r.id)))}">#${r.id}<br>${esc(r.mode)}</th>`;
  }).join("");
  const body = rows.map(([qid, s], i) => {
    const first = i === 0 || rows[i - 1][0] !== qid;
    return `<tr><th>${first ? esc(qid) : ""}</th><td>${esc(s)}</td>` + runs.map((r) => {
      const rank = r.ranks[qid]?.[s];
      return `<td class="rank ${rankClass(rank)}">${rank ?? ""}</td>`;
    }).join("") + "</tr>";
  }).join("");
  $("watch").innerHTML = `<thead><tr><th>Question</th><th>Section</th>${head}</tr></thead><tbody>${body}</tbody>`;
}

// ---------------------------------------------------------------- question detail

async function renderDrill() {
  const [A, B] = await Promise.all([record(state.a), record(state.b)]);
  const items = (B || A)?.items || [];
  const sel = $("pick-q");
  if (!items.length) { sel.innerHTML = ""; $("drill-a").innerHTML = $("drill-b").innerHTML = ""; $("drill-question").textContent = ""; return; }
  if (!items.some((it) => it.id === state.q)) state.q = items.find((it) => state.meta.watch_ids.includes(it.id))?.id || items[0].id;
  sel.innerHTML = items.map((it) => `<option value="${esc(it.id)}">${esc(it.id)} (${esc(it.difficulty)})</option>`).join("");
  sel.value = state.q;
  const item = items.find((it) => it.id === state.q);
  $("drill-question").innerHTML = `${esc(item.question)}<br><strong>Expected:</strong> ${esc(item.expected_sections.join(", "))}`;
  $("drill-a").innerHTML = drillSide("a", "From", A, state.a);
  $("drill-b").innerHTML = drillSide("b", "To", B, state.b);
}

function drillSide(side, word, rec, id) {
  const run = runById(id);
  if (!rec) return `<div class="${side}"><p class="empty">Pick a run to compare.</p></div>`;
  const it = rec.items.find((x) => x.id === state.q);
  const title = `<h3>${word}: ${esc(runLabel(run))}</h3>`;
  if (!it) return `<div class="${side}">${title}<p class="empty">This question is not in run #${id} (older golden set).</p></div>`;
  const fusion = rec.meta.mode === "fusion";
  const queries = it.queries ? `<p class="hint">Queries used:</p><ol>${it.queries.map((q) => `<li>${esc(q)}</li>`).join("")}</ol>` : "";
  const head = fusion ? "<th>Rank in each query</th>" : `<th class="num">Dense rank</th><th class="num">BM25 rank</th>`;
  const rows = it.top.concat(it.missed).map((r) => {
    const missed = it.missed.includes(r);
    const extra = fusion
      ? `<td>${(r.per_query || []).map((x) => x ?? "–").join(" / ")}</td>`
      : `<td class="num">${r.dense ? r.dense[0] : "–"}</td><td class="num">${r.bm25 ? r.bm25[0] : "–"}</td>`;
    return `<tr class="${missed ? "missed" : ""} ${r.rank === 3 ? "cut" : ""}"><td class="num">${r.rank}</td>
      <td class="${r.expected ? "expected" : ""}">${esc(r.section_id)}${r.expected ? " ✓" : ""}</td>${extra}<td class="file" title="${esc(r.source)}">${esc(r.source.replace(/\.md$/, "").replace(/_/g, " "))}</td></tr>`;
  }).join("");
  return `<div class="${side}">${title}${queries}
    <div class="scroll"><table><thead><tr><th class="num">Rank</th><th>Section</th>${head}<th>File</th></tr></thead>
    <tbody>${rows}</tbody></table></div>
    <p class="hint">Above the line: the 3 chunks sent to the LLM. ✓ = expected section.</p></div>`;
}

// ---------------------------------------------------------------- runs table

function renderRuns() {
  const runs = visibleRuns();
  if (!runs.length) { $("runs").innerHTML = `<tr><td class="empty">No runs stored yet.</td></tr>`; return; }
  const head = `<thead><tr><th>Run</th><th>When</th><th>Technique</th><th>Golden set</th>
    ${SCORES.map((s) => `<th class="num">${s.name}</th>`).join("")}<th>Compare</th><th>Note</th><th></th></tr></thead>`;
  const body = runs.map((r) => `<tr class="${isCurrent(r) ? "" : "old"}">
      <td>#${r.id}</td><td>${esc(r.run_at)}</td><td>${esc(r.mode)}</td><td>${esc(r.golden_version || "before v1")}</td>
      ${SCORES.map((s) => { const v = s.get(r); return `<td class="num">${v == null ? "–" : s.show(v, r).replace(/<[^>]+>/g, "")}</td>`; }).join("")}
      <td><button type="button" class="tag ${r.id === state.a ? "on-a" : ""}" data-set="a" data-id="${r.id}" aria-label="Compare from run ${r.id}">From</button>
          <button type="button" class="tag ${r.id === state.b ? "on-b" : ""}" data-set="b" data-id="${r.id}" aria-label="Compare to run ${r.id}">To</button></td>
      <td class="note">${esc(r.note)}</td>
      <td><button type="button" class="quiet" data-delete="${r.id}">Delete</button></td></tr>`).join("");
  $("runs").innerHTML = head + `<tbody>${body}</tbody>`;
}

// ---------------------------------------------------------------- running evals

function showStatus(s) {
  const el = $("run-status");
  $("run-button").disabled = s.running;
  $("run-log-box").hidden = !s.log?.length;
  $("run-log").textContent = (s.log || []).join("\n");
  $("run-log").scrollTop = $("run-log").scrollHeight;
  el.className = "status";
  if (s.running) {
    el.textContent = `Running ${s.mode} since ${s.started_at}. This takes about a minute.`;
  } else if (s.returncode === 0) {
    el.className = "status ok";
    el.textContent = `Run #${s.run_id} saved at ${s.finished_at}. "What changed" now compares it with your previous ${s.mode} run.`;
  } else if (s.returncode != null) {
    el.className = "status err";
    el.textContent = s.hint || `The eval stopped with an error (exit code ${s.returncode}). Open the run log for details.`;
    $("run-log-box").open = true;
  }
}

function poll() {
  clearInterval(state.polling);
  state.polling = setInterval(async () => {
    const s = await api("/api/status");
    showStatus(s);
    if (!s.running) {
      clearInterval(state.polling);
      if (s.returncode === 0 && s.run_id) {
        // Compare the new run with the previous run of the same technique: "what did my change do?"
        const prev = state.runs.find((r) => r.mode === s.mode && isCurrent(r));
        await reloadRuns({ b: s.run_id, a: prev?.id ?? null });
      }
    }
  }, 1000);
}

// ---------------------------------------------------------------- events

$("run-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  try {
    const s = await api("/api/run", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: $("run-mode").value, note: $("run-note").value }),
    });
    showStatus(s);
    poll();
  } catch (err) {
    $("run-status").className = "status err";
    $("run-status").textContent = err.message;
  }
});

$("pick-a").addEventListener("change", (e) => { state.a = Number(e.target.value); renderAll(); });
$("pick-b").addEventListener("change", (e) => { state.b = Number(e.target.value); renderAll(); });
$("pick-q").addEventListener("change", (e) => { state.q = e.target.value; renderDrill(); });
$("show-old").addEventListener("change", (e) => { state.showOld = e.target.checked; chooseDefaults(); renderAll(); });

$("runs").addEventListener("click", async (e) => {
  const set = e.target.closest("button[data-set]");
  if (set) {
    state[set.dataset.set] = Number(set.dataset.id);
    return renderAll();
  }
  const del = e.target.closest("button[data-delete]");
  if (del && confirm(`Delete run #${del.dataset.delete}? This can't be undone.`)) {
    try {
      await api(`/api/runs/${del.dataset.delete}`, { method: "DELETE" });
      delete state.recs[del.dataset.delete];
      await reloadRuns();
    } catch (err) {
      alert(err.message);
    }
  }
});

load().catch((err) => {
  $("golden-line").textContent = `Could not load the dashboard: ${err.message} Is python -m dashboard.server running?`;
});
