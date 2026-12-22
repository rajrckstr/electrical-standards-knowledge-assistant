// Retrieval experiment journal: reads /api/* from dashboard/server.py. No dependencies.
// One tab per golden set (scores on different golden sets are not comparable). Two views of the
// selected tab: the experiment journal (a row per run) and the golden set questions (ranks per question).
// Hit rate, recall and precision are shown for sections or files at the top 1, 3 or 5 chunks.

const state = {
  meta: null, runs: [], tab: null, sel: null, cmp: null, recs: {}, q: null, polling: null,
  level: "section", k: 3, view: "journal", filter: "all",
};

const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (v) => `${Math.round(v * 100)}%`;
const runById = (id) => state.runs.find((r) => r.id === id);
const day = (t) => new Date(t.replace(" ", "T")).toLocaleDateString(undefined, { day: "numeric", month: "short" });
const time = (t) => t.slice(11, 16);
const BEFORE_V1 = "before v1";
const SYSTEM_NOTES = new Set(["", "imported", "recorded from notes"]);
const kIdx = () => state.meta.ks.indexOf(state.k);

// The three metrics, for the chosen level (section or file) and k. get() returns 0..1, or null if the run did not measure it.
const METRICS = [
  { key: "hit", name: "Hit rate", count: true,
    get: (r) => r.summary?.[state.level]?.hit?.[kIdx()] ?? null,
    means: () => `questions with at least one expected ${state.level} in the top ${state.k}` },
  { key: "recall", name: "Recall",
    get: (r) => r.summary?.[state.level]?.recall?.[kIdx()] ?? null,
    means: () => `share of all expected ${state.level}s found in the top ${state.k}` },
  { key: "precision", name: "Precision",
    get: (r) => r.summary?.[state.level]?.precision?.[kIdx()] ?? null,
    ceiling: (r) => r.precision_max?.[state.level]?.[kIdx()] ?? null,
    means: () => state.level === "file"
      ? `share of the top ${state.k} chunks that come from an expected file`
      : `share of the top ${state.k} chunks that are an expected section` },
];

function showMetric(m, r, v) {
  if (v == null) return `<span class="nm">not measured</span>`;
  return m.count ? `${pct(v)} <small>${Math.round(v * r.questions)} of ${r.questions}</small>` : pct(v);
}

// Change from the previous run, in percentage points.
function delta(m, prev, r) {
  const v = m.get(r), p = prev && m.get(prev);
  if (v == null || p == null) return "";
  const d = Math.round(v * 100) - Math.round(p * 100);
  if (d === 0) return `<span class="delta same">no change</span>`;
  return `<span class="delta ${d > 0 ? "up" : "down"}">${d > 0 ? "+" : "−"}${Math.abs(d)} pts</span>`;
}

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

// ---------------------------------------------------------------- tabs, runs, loading

function versions() {
  const seen = [...new Set(state.runs.map((r) => r.golden_version || BEFORE_V1))];
  // Current golden set first, then newer before older, "before v1" last.
  const order = (v) => (v === state.meta.golden_version ? -1e6 : v === BEFORE_V1 ? 1e6 : -Number(v.slice(1)));
  return seen.sort((a, b) => order(a) - order(b));
}

function runsIn(v) {
  return state.runs.filter((r) => (r.golden_version || BEFORE_V1) === v)
    .sort((a, b) => a.run_at.localeCompare(b.run_at) || a.id - b.id);   // the order you tried them
}

// Default comparison: your previous run of the same technique, else the run just before it.
function defaultCompare(run) {
  if (!run) return null;
  const list = runsIn(run.golden_version || BEFORE_V1).filter((r) => r.run_at < run.run_at || (r.run_at === run.run_at && r.id < run.id));
  const sameMode = [...list].reverse().find((r) => r.mode === run.mode && r.source !== "recorded");
  const any = [...list].reverse().find((r) => r.source !== "recorded");
  return (sameMode || any)?.id ?? null;
}

async function load() {
  state.meta = await api("/api/meta");
  $("run-mode").innerHTML = state.meta.modes.map((m) => `<option>${esc(m)}</option>`).join("");
  $("run-mode").value = state.meta.modes.includes("hybrid") ? "hybrid" : state.meta.modes[0];
  await reloadRuns();
  const status = await api("/api/status");
  if (status.running) { showStatus(status); poll(); }
}

async function reloadRuns(selectId, opts) {
  state.runs = await api("/api/runs");
  const vs = versions();
  if (selectId && runById(selectId)) state.tab = runById(selectId).golden_version || BEFORE_V1;
  if (!vs.includes(state.tab)) state.tab = vs[0] ?? state.meta.golden_version;
  if (selectId) state.sel = selectId;
  if (!runsIn(state.tab).some((r) => r.id === state.sel)) state.sel = runsIn(state.tab).at(-1)?.id ?? null;
  state.cmp = defaultCompare(runById(state.sel));
  $("golden-line").textContent = `${state.runs.length} runs stored. Current golden set: ${state.meta.golden_version}.`;
  await renderAll(opts);
}

async function select(id) {
  state.sel = id;
  state.cmp = defaultCompare(runById(id));
  state.q = null;
  await renderAll();
}

async function renderAll(opts) {
  renderTabs();
  renderMetricBar();
  renderStrip();
  renderJournal();
  await Promise.all([applyView(), renderDetail(opts)]);
}

function renderTabs() {
  $("tabs").innerHTML = versions().map((v) => {
    const rs = runsIn(v);
    const q = rs.find((r) => r.questions)?.questions;
    const on = v === state.tab;
    return `<button type="button" class="tab" role="tab" aria-selected="${on}" tabindex="${on ? 0 : -1}" data-tab="${esc(v)}">
      ${v === BEFORE_V1 ? "Before v1" : `Golden set ${esc(v)}`}
      <small>${q ? `${q} questions, ` : ""}${rs.length} ${rs.length === 1 ? "run" : "runs"}</small>
      ${v === state.meta.golden_version ? `<span class="current">current</span>` : ""}</button>`;
  }).join("");
}

// ---------------------------------------------------------------- metric settings and summary strip

function renderMetricBar() {
  const seg = (items, cur, attr, label) =>
    `<div class="seg" role="group" aria-label="${label}">${items.map(([v, l]) =>
      `<button type="button" data-${attr}="${v}" aria-pressed="${String(v) === String(cur)}">${l}</button>`).join("")}</div>`;
  $("metric-bar").innerHTML = `
    <div class="metric-controls">
      <span class="label">Measure</span>${seg([["section", "Sections"], ["file", "Files"]], state.level, "level", "Measure sections or files")}
      <span class="label">in the top</span>${seg(state.meta.ks.map((k) => [k, String(k)]), state.k, "k", "Number of top chunks")}
      <span class="label">chunks${state.k === 3 ? " (the ones sent to the LLM)" : ""}</span>
    </div>
    <dl class="defs">${METRICS.map((m) => `<div><dt>${m.name}</dt><dd>${m.means()}</dd></div>`).join("")}</dl>`;
}

function renderStrip() {
  const rs = runsIn(state.tab);
  const q = rs.find((r) => r.questions)?.questions ?? "–";
  const best = (m) => {
    let top = null;
    for (const r of rs) { const v = m.get(r); if (v != null && (top == null || v > m.get(top) + 1e-9)) top = r; }
    return top;
  };
  const cells = [`<div class="kpi"><span class="label">Questions</span><span class="value">${q}</span>
    <span class="by">${state.tab === BEFORE_V1 ? "original GS-019" : `golden set ${esc(state.tab)}`}</span></div>`];
  for (const m of METRICS) {
    const r = best(m);
    const ceil = m.ceiling ? rs.map((x) => m.ceiling(x)).find((v) => v != null) : null;
    cells.push(`<div class="kpi"><span class="label">Best ${m.name.toLowerCase()} @${state.k}, ${state.level}s</span>
      <span class="value">${r ? pct(m.get(r)) : "–"}</span>
      <span class="by">${r ? `run #${r.id}, ${esc(r.mode)}` : "not measured on this golden set"}${ceil != null ? `. Most possible: ${pct(ceil)}` : ""}</span></div>`);
  }
  $("strip").innerHTML = cells.join("");
}

// ---------------------------------------------------------------- journal

function verdictChip(v) {
  return v ? `<span class="verdict ${esc(v)}">${esc(v)}</span>` : `<span class="verdict none">no verdict</span>`;
}

function renderJournal() {
  const rs = runsIn(state.tab);
  if (!rs.length) {
    $("journal").innerHTML = `<tbody><tr><td class="empty">No runs on this golden set yet. Pick a technique above and run an eval.</td></tr></tbody>`;
    return;
  }
  const head = `<thead><tr><th>Run</th><th>Technique and change</th><th>When</th>
    ${METRICS.map((m) => `<th class="num" title="${esc(m.name)}: ${esc(m.means())}">${m.name} <small>@${state.k}</small></th>`).join("")}<th>Verdict</th></tr></thead>`;
  const body = rs.map((r, i) => {
    // Change is measured against the previous real run; a recorded run (notes only) is never the base.
    const prev = rs.slice(0, i).reverse().find((x) => x.source !== "recorded") ?? null;
    const changed = SYSTEM_NOTES.has(r.note) ? "" : `<span class="changed">${esc(r.note)}</span>`;
    const scores = METRICS.map((m) => {
      const v = m.get(r), c = m.ceiling?.(r);
      return `<td class="num score">${showMetric(m, r, v)}${delta(m, prev, r)}${c != null && v != null ? `<span class="ceil">of ${pct(c)} possible</span>` : ""}</td>`;
    }).join("");
    const obs = r.observation
      ? `<p class="observation">${esc(r.observation)}</p>`
      : `<p class="observation empty">No observation yet. Select the run to write one.</p>`;
    return `<tr class="run ${r.id === state.sel ? "selected" : ""}" data-id="${r.id}">
        <td><button type="button" class="run-id" data-id="${r.id}" aria-label="Show run ${r.id}">#${r.id}</button>
          ${r.source === "recorded" ? `<span class="recorded">recorded</span>` : ""}</td>
        <td><span class="tech">${esc(r.mode)}</span>${changed}</td>
        <td class="when">${esc(day(r.run_at))}<br>${esc(time(r.run_at))}</td>
        ${scores}<td>${verdictChip(r.verdict)}</td></tr>
      <tr class="obs ${r.id === state.sel ? "selected" : ""}" data-id="${r.id}"><td></td><td colspan="${METRICS.length + 3}">${obs}</td></tr>`;
  }).join("");
  $("journal").innerHTML = head + `<tbody>${body}</tbody>`;
}

// ---------------------------------------------------------------- views: journal | golden set questions

async function applyView() {
  const golden = state.view === "golden";
  $("view-journal").hidden = golden;
  $("view-golden").hidden = !golden;
  $("journal-title").textContent = golden ? "Golden set questions" : "Experiments on this golden set";
  $("view-hint").textContent = golden
    ? "Rank of every expected section for each question, in the selected run next to the run you compare it with. Select a question to see the top chunks."
    : "In the order you ran them. Select a run to write your observation and see what moved.";
  document.querySelectorAll("#view-switch [data-view]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.view === state.view)));
  if (golden) await renderGolden();
}

function expectedRanks(item) {
  const out = {};
  for (const r of item.top.concat(item.missed)) if (r.expected) out[r.section_id] = r.rank;
  return out;
}

function rankClass(r) {
  if (r == null) return "";
  return r === 1 ? "r1" : r <= 3 ? "r3" : r <= 5 ? "r5" : r <= 20 ? "r20" : "rfar";
}
const chip = (s, rank) => `<span class="rank ${rankClass(rank)}" title="${esc(s)} at rank ${rank ?? "?"}">${esc(s)} ${rank ?? "?"}</span>`;

// "better" if any expected section moved up and none down, "worse" if the reverse, "mixed" if both.
function changeOf(item, before, now) {
  if (!before) return null;
  let up = false, down = false;
  for (const s of item.expected_sections) {
    const a = before[s], b = now[s];
    if (a == null || b == null || a === b) continue;
    if (b < a) up = true; else down = true;
  }
  return up && down ? "mixed" : up ? "better" : down ? "worse" : "same";
}
const CHANGE_LABEL = { better: "↑ better", worse: "↓ worse", mixed: "↕ mixed", same: "same" };

async function renderGolden() {
  const rs = runsIn(state.tab).filter((r) => r.source !== "recorded");   // recorded runs have no per-question data
  const opt = (r, cur) => `<option value="${r.id}" ${r.id === cur ? "selected" : ""}>#${r.id} ${esc(r.mode)}, ${esc(day(r.run_at))}</option>`;
  const toolsHead = `<label>Run
      <select id="g-run">${state.sel && rs.some((r) => r.id === state.sel) ? "" : `<option value="">Choose a run</option>`}${rs.map((r) => opt(r, state.sel)).join("")}</select></label>`;
  const sel = rs.find((r) => r.id === state.sel);
  if (!sel) {
    $("golden-tools").innerHTML = toolsHead;
    $("golden").innerHTML = `<tbody><tr><td class="empty">${rs.length ? "Choose a run to see its ranks. The selected run is a recorded one without per-question data." : "No run with per-question data on this golden set."}</td></tr></tbody>`;
    return;
  }
  const [rec, base] = await Promise.all([record(sel.id), record(state.cmp)]);
  const baseRanks = Object.fromEntries((base?.items ?? []).map((it) => [it.id, expectedRanks(it)]));
  const watch = new Set(state.meta.watch_ids);
  const rows = rec.items.map((it) => {
    const now = expectedRanks(it), before = base ? baseRanks[it.id] ?? null : null;
    return { it, now, before, change: base ? changeOf(it, before, now) : null };
  });
  const counts = { all: rows.length, watch: rows.filter((r) => watch.has(r.it.id)).length,
    changed: rows.filter((r) => r.change && r.change !== "same").length };
  if (state.filter === "changed" && !base) state.filter = "all";
  const shown = rows.filter((r) => state.filter === "watch" ? watch.has(r.it.id) : state.filter === "changed" ? r.change && r.change !== "same" : true);

  const others = rs.filter((r) => r.id !== sel.id);
  const filters = [["all", `All questions (${counts.all})`], ["watch", `Watch list (${counts.watch})`], ["changed", `Changed (${counts.changed})`]];
  $("golden-tools").innerHTML = `${toolsHead}
    <label>Compared with
      <select class="pick-cmp">${others.length ? others.map((r) => opt(r, state.cmp)).join("") : `<option value="">No other run</option>`}</select></label>
    <div class="seg" role="group" aria-label="Which questions">${filters.map(([v, l]) =>
      `<button type="button" data-filter="${v}" aria-pressed="${state.filter === v}" ${v === "changed" && !base ? "disabled" : ""}>${l}</button>`).join("")}</div>`;

  const cols = base ? 5 : 3;
  const head = `<thead><tr><th>Question</th><th>Text</th>${base ? `<th>Run #${base.meta.run_id}</th>` : ""}<th>Run #${sel.id}</th>${base ? "<th>Change</th>" : ""}</tr></thead>`;
  const chips = (it, ranks) => `<div class="chips">${it.expected_sections.map((s) => chip(s, ranks?.[s])).join("")}</div>`;
  const body = shown.map(({ it, now, before, change }) => {
    const open = state.q === it.id;
    const row = `<tr class="qrow ${open ? "on" : ""}" data-q="${esc(it.id)}" tabindex="0" aria-expanded="${open}">
      <th>${esc(it.id)}${watch.has(it.id) ? `<span class="watch-tag">watch</span>` : ""}<small class="level">${esc(it.difficulty)}</small></th>
      <td class="qtext"><div>${esc(it.question)}</div></td>
      ${base ? `<td>${before ? chips(it, before) : "–"}</td>` : ""}
      <td>${chips(it, now)}</td>
      ${base ? `<td>${change ? `<span class="chg ${change}">${CHANGE_LABEL[change]}</span>` : "–"}</td>` : ""}</tr>`;
    return open ? row + `<tr class="qdetail"><td colspan="${cols}">${chunkHtml(it, sel, rec.meta)}</td></tr>` : row;
  }).join("");
  $("golden").innerHTML = head + `<tbody>${body || `<tr><td class="empty" colspan="${cols}">No questions match this filter.</td></tr>`}</tbody>`;
}

function chunkHtml(it, run, meta) {
  const fusion = run.mode === "fusion", dense = run.mode === "dense";
  const num = (v) => (v == null ? "–" : v.toFixed(4));
  const rankOf = (x) => (x ? x[0] : "–");
  const extra = (r) => fusion
    ? `<td>${(r.per_query ?? []).map((x) => x ?? "–").join(" / ") || "–"}</td>`
    : dense ? "" : `<td class="num">${rankOf(r.dense)}</td><td class="num">${rankOf(r.bm25)}</td>`;
  const row = (r, far) => `<tr class="${r.expected ? "expected" : ""} ${r.rank === 3 && !far ? "cut" : ""}">
      <td class="num">${r.rank}</td><td class="mono">${esc(r.section_id)}${r.expected ? " ✓" : ""}</td>
      <td class="num score-cell">${num(r.score)}</td>${extra(r)}
      <td>${esc(r.section_title || r.source)}${far ? ` <span class="far">expected, ranked below the top ${it.top.length}</span>` : ""}</td></tr>`;
  const head = `<thead><tr><th class="num">Rank</th><th>Section</th><th class="num">${dense ? "Cosine score" : "RRF score"}</th>
    ${fusion ? "<th>Rank in each query</th>" : dense ? "" : `<th class="num">Dense rank</th><th class="num">BM25 rank</th>`}<th>Chunk</th></tr></thead>`;
  const k = meta?.rrf_k ?? 60, lists = fusion ? (it.queries?.length ?? 4) : 2;
  const hint = dense
    ? "Cosine score: similarity between the question and the chunk."
    : `RRF score = sum of 1 / (${k} + rank) over ${fusion ? `the ${lists} queries' hybrid rankings` : "the dense and BM25 rankings"}. The most a chunk can score is ${(lists / (k + 1)).toFixed(4)} (rank 1 in every list). A chunk outside every top-20 list scores 0.`;
  const queries = it.queries ? `<p class="muted">Queries fusion ran:</p><ol class="muted">${it.queries.map((q) => `<li>${esc(q)}</li>`).join("")}</ol>` : "";
  return `<p>${esc(it.question)}</p><h3>Top chunks in run #${run.id}</h3>
    <div class="scroll"><table class="chunk-table">${head}<tbody>${it.top.map((r) => row(r, false)).join("")}${it.missed.map((r) => row(r, true)).join("")}</tbody></table></div>
    <p class="cut-note">Above the blue line: the 3 chunks sent to the LLM. ✓ = expected section.</p>
    <p class="cut-note">${hint}</p>${queries}`;
}

// ---------------------------------------------------------------- detail panel

function scoresHtml(run) {
  return METRICS.map((m) => {
    const v = m.get(run), c = m.ceiling?.(run);
    return `<div><span>${m.name}</span><strong>${showMetric(m, run, v)}</strong><span>top ${state.k}, ${state.level}s${c != null && v != null ? `. Most possible: ${pct(c)}` : ""}</span></div>`;
  }).join("");
}

async function renderDetail({ focusObservation = false } = {}) {
  const run = runById(state.sel);
  if (!run) {
    $("detail-title").textContent = "Select a run";
    $("detail-body").innerHTML = `<p class="muted">Pick a row in the journal.</p>`;
    return;
  }
  $("detail-title").textContent = `Run #${run.id}: ${run.mode}`;
  const rec = await record(run.id);
  const recorded = run.source === "recorded";
  const verdicts = state.meta.verdicts.map((v) => `<option value="${v}" ${v === run.verdict ? "selected" : ""}>${v}</option>`).join("");
  const others = runsIn(state.tab).filter((r) => r.id !== run.id && r.source !== "recorded");

  $("detail-body").innerHTML = `
    <p class="detail-meta">${esc(day(run.run_at))} at ${esc(time(run.run_at))}, ${run.golden_version === BEFORE_V1 || !run.golden_version ? "before golden set v1" : `golden set ${esc(run.golden_version)}`}.
      ${SYSTEM_NOTES.has(run.note) ? "" : `Change: <strong>${esc(run.note)}</strong>`}</p>
    ${recorded ? `<p class="notice">Recorded from your notes, so only these headline numbers exist. There is no per-question data to compare.</p>` : ""}
    <form class="obs-form" id="obs-form">
      <label>What did you observe?
        <textarea id="obs-text" rows="4" maxlength="${state.meta.max_observation}" placeholder="What moved, why you think it moved, and what you will try next.">${esc(run.observation)}</textarea>
      </label>
      <div class="obs-row">
        <label>Verdict
          <select id="obs-verdict"><option value="" ${run.verdict ? "" : "selected"}>no verdict</option>${verdicts}</select>
        </label>
        <span id="obs-saved" class="obs-saved" role="status" aria-live="polite"></span>
        <button type="submit" class="primary">Save observation</button>
      </div>
    </form>
    <div class="scores" id="detail-scores">${scoresHtml(run)}</div>
    ${recorded ? "" : `
    <h3>What moved</h3>
    <div class="compare-row"><label for="pick-cmp">Compared with</label>
      <select id="pick-cmp" class="pick-cmp">${others.length ? others.map((r) => `<option value="${r.id}" ${r.id === state.cmp ? "selected" : ""}>#${r.id} ${esc(r.mode)}, ${esc(day(r.run_at))}</option>`).join("") : "<option>No other run on this golden set</option>"}</select></div>
    <div id="moved"></div>
    <p><button type="button" class="quiet link" id="open-golden">See every golden set question</button></p>`}
    <p><button type="button" class="quiet" id="delete-run">Delete run #${run.id}</button></p>`;

  if (!recorded && rec.items.length) await renderMoved(rec);
  if (focusObservation) $("obs-text").focus();
}

function describe(a, b) {
  if (b === 1) return "now first";
  if (a <= 3 && b > 3) return "left the top 3";
  if (a > 3 && b <= 3) return "now in the top 3";
  return b <= 3 ? "still in the top 3" : "still outside the top 3";
}

async function renderMoved(rec) {
  const box = $("moved");
  if (!box) return;
  if (!state.cmp) { box.innerHTML = `<p class="empty">This is the first run on this golden set, so there is nothing to compare with.</p>`; return; }
  const base = await record(state.cmp);
  const before = Object.fromEntries(base.items.map((it) => [it.id, expectedRanks(it)]));
  const better = [], worse = [], changedQ = new Set();
  for (const it of rec.items) {
    if (!before[it.id]) continue;
    const now = expectedRanks(it);
    for (const s of it.expected_sections) {
      const a = before[it.id][s], b = now[s];
      if (a == null || b == null || a === b) continue;
      changedQ.add(it.id);
      (b < a ? better : worse).push({ id: it.id, s, a, b });
    }
  }
  const list = (rows, cls) => rows.length
    ? `<ul class="moves ${cls}">${rows.map((m) => `<li><strong>${esc(m.id)}</strong><span class="mono">${esc(m.s)}</span>
        <span>rank ${m.a} → ${m.b} <span class="what">${describe(m.a, m.b)}</span></span></li>`).join("")}</ul>`
    : `<p class="empty">None.</p>`;
  const same = rec.items.length - changedQ.size;
  box.innerHTML = `<p class="muted">${better.length} expected ${better.length === 1 ? "section" : "sections"} moved up, ${worse.length} moved down, ${same} ${same === 1 ? "question" : "questions"} unchanged.</p>
    <h3 class="up">Better (${better.length})</h3>${list(better, "better")}
    <h3 class="down">Worse (${worse.length})</h3>${list(worse, "worse")}`;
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
    el.textContent = `Run #${s.run_id} saved at ${s.finished_at}. Write down what you observe in the panel on the right.`;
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
      if (s.returncode === 0 && s.run_id) await reloadRuns(s.run_id, { focusObservation: true });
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

$("tabs").addEventListener("click", (e) => {
  const t = e.target.closest("[data-tab]");
  if (!t) return;
  state.tab = t.dataset.tab;
  select(runsIn(state.tab).at(-1)?.id ?? null);
});

$("tabs").addEventListener("keydown", (e) => {
  if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return;
  const tabs = [...document.querySelectorAll(".tab")];
  const i = tabs.indexOf(document.activeElement);
  const next = tabs[(i + (e.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
  const name = next.dataset.tab;
  next.click();                                   // re-renders the tabs, so focus the new element
  document.querySelector(`.tab[data-tab="${CSS.escape(name)}"]`)?.focus();
});

$("metric-bar").addEventListener("click", (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.level) state.level = b.dataset.level;
  else if (b.dataset.k) state.k = Number(b.dataset.k);
  else return;
  renderMetricBar();
  renderStrip();
  renderJournal();
  const run = runById(state.sel);
  if ($("detail-scores") && run) $("detail-scores").innerHTML = scoresHtml(run);   // leaves an unsaved observation alone
});

$("view-switch").addEventListener("click", (e) => {
  const b = e.target.closest("[data-view]");
  if (!b) return;
  state.view = b.dataset.view;
  applyView();
});

$("journal").addEventListener("click", (e) => {
  const row = e.target.closest("tr[data-id]");
  if (row) select(Number(row.dataset.id));
});

async function changeCompare(id) {
  state.cmp = id || null;
  document.querySelectorAll(".pick-cmp").forEach((el) => { el.value = String(id); });
  const run = runById(state.sel);
  if ($("moved") && run) await renderMoved(await record(run.id));
  if (state.view === "golden") await renderGolden();
}

$("golden-tools").addEventListener("change", (e) => {
  if (e.target.id === "g-run" && e.target.value) select(Number(e.target.value));
  else if (e.target.classList.contains("pick-cmp")) changeCompare(Number(e.target.value));
});

$("golden-tools").addEventListener("click", (e) => {
  const f = e.target.closest("[data-filter]");
  if (f && !f.disabled) { state.filter = f.dataset.filter; renderGolden(); }
});

async function toggleQuestion(id) {
  state.q = state.q === id ? null : id;
  await renderGolden();
  document.querySelector(`.qrow[data-q="${CSS.escape(id)}"]`)?.focus();
}

$("golden").addEventListener("click", (e) => {
  const row = e.target.closest(".qrow");
  if (row) toggleQuestion(row.dataset.q);
});

$("golden").addEventListener("keydown", (e) => {
  const row = e.target.closest(".qrow");
  if (row && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); toggleQuestion(row.dataset.q); }
});

$("detail-body").addEventListener("submit", async (e) => {
  if (e.target.id !== "obs-form") return;
  e.preventDefault();
  const saved = $("obs-saved");
  try {
    const meta = await api(`/api/runs/${state.sel}`, {
      method: "PATCH", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ observation: $("obs-text").value, verdict: $("obs-verdict").value }),
    });
    Object.assign(runById(state.sel), { observation: meta.observation, verdict: meta.verdict });
    if (state.recs[state.sel]) Object.assign(state.recs[state.sel].meta, meta);
    renderJournal();
    saved.className = "obs-saved";
    saved.textContent = "Saved.";
  } catch (err) {
    saved.className = "obs-saved err";
    saved.textContent = err.message;
  }
});

$("detail-body").addEventListener("change", (e) => {
  if (e.target.classList.contains("pick-cmp")) changeCompare(Number(e.target.value));
});

$("detail-body").addEventListener("click", async (e) => {
  if (e.target.id === "open-golden") {
    state.view = "golden";
    await applyView();
    $("journal-title").scrollIntoView({ block: "start" });
    return;
  }
  if (e.target.id === "delete-run") {
    const id = state.sel;
    if (!confirm(`Delete run #${id} and its observation? This can't be undone.`)) return;
    try {
      await api(`/api/runs/${id}`, { method: "DELETE" });
      delete state.recs[id];
      state.sel = null;
      await reloadRuns();
    } catch (err) {
      alert(err.message);
    }
  }
});

load().catch((err) => {
  $("golden-line").textContent = `Could not load the dashboard: ${err.message} Is python -m dashboard.server running?`;
});
