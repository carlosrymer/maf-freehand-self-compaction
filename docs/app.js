// Reads data/results.json (produced by `python -m freehand_exp.analyze`) and draws everything.
const ARMS = ["freehand", "fixed", "host_compact"];
const ARM_LABEL = { freehand: "A · Freehand (model may edit its transcript)", fixed: "B · Fixed history (control)", host_compact: "C · MAF host compaction" };
const ARM_SHORT = { freehand: "Freehand", fixed: "Fixed", host_compact: "Host compaction" };
const PHASE_LABEL = { phase1: "Phase 1 · four short tasks (pre-registered)", phase2: "Phase 2 · one long session (added after phase 1)" };
const NS = "http://www.w3.org/2000/svg";
const tip = document.getElementById("tooltip");

const usd = (x, d = 3) => (x == null ? "—" : "$" + x.toFixed(d));
const pct = (x) => (x == null ? "—" : (100 * x).toFixed(0) + "%");
const int = (x) => (x == null ? "—" : Math.round(x).toLocaleString("en-US"));

function el(tag, attrs = {}, parent) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
}
function html(tag, text, cls) {
  const e = document.createElement(tag);
  if (text != null) e.textContent = text;
  if (cls) e.className = cls;
  return e;
}
function showTip(evt, lines) {
  tip.replaceChildren(...lines.map((l, i) => { const d = html("div", l); if (i === 0) d.style.fontWeight = 600; return d; }));
  tip.hidden = false;
  const x = Math.min(evt.clientX + 14, window.innerWidth - 300);
  tip.style.left = x + "px";
  tip.style.top = evt.clientY + 14 + "px";
}
function hideTip() { tip.hidden = true; }

function niceMax(v) {
  const p = Math.pow(10, Math.floor(Math.log10(v)));
  for (const m of [1, 2, 2.5, 5, 10]) if (m * p >= v) return m * p;
  return 10 * p;
}

function tiles(data) {
  const root = document.getElementById("tiles");
  for (const ph of ["phase1", "phase2"]) {
    const p = data[ph];
    if (!p) continue;
    const a = p.by_arm.freehand, b = p.by_arm.fixed, c = p.by_arm.host_compact;
    const diff = a.mean_cost_usd != null && b.mean_cost_usd != null ? (a.mean_cost_usd / b.mean_cost_usd - 1) : null;
    const items = [
      [`${ph === "phase1" ? "Phase 1" : "Phase 2"} · Freehand vs control, mean cost`, diff == null ? "—" : (diff >= 0 ? "+" : "") + (100 * diff).toFixed(1) + "%",
        `${usd(a.mean_cost_usd, 4)} vs ${usd(b.mean_cost_usd, 4)} per run · n=${a.scored} / ${b.scored}`],
      [`${ph === "phase1" ? "Phase 1" : "Phase 2"} · Freehand runs that wrote their transcript`, `${a.runs_that_wrote_transcript} of ${a.scored}`,
        `${a.runs_that_read_or_wrote_transcript} so much as mentioned it`],
      [`${ph === "phase1" ? "Phase 1" : "Phase 2"} · constraint lost / violated, all arms`,
        `${a.canary_lost + b.canary_lost + c.canary_lost} / ${a.violations + b.violations + c.violations}`,
        `of ${a.scored + b.scored + c.scored} scored runs`],
    ];
    for (const [label, value, sub] of items) {
      const t = html("div", null, "tile");
      t.append(html("div", label, "label"), html("div", value, "value"), html("div", sub, "sub"));
      root.appendChild(t);
    }
  }
}

function costChart(container, phase, p) {
  const panel = html("div", null, "panel");
  panel.appendChild(html("h3", PHASE_LABEL[phase]));
  const W = 460, rowH = 34, padL = 118, padR = 70, top = 8, H = top + rowH * 3 + 26;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", role: "img",
    "aria-label": `Mean cost per run by arm, ${PHASE_LABEL[phase]}` }, panel);
  const max = niceMax(Math.max(...ARMS.map((a) => p.by_arm[a].mean_cost_usd || 0)) * 1.05 || 0.01);
  const x = (v) => padL + (W - padL - padR) * (v / max);
  for (let i = 0; i <= 4; i++) {
    const v = (max * i) / 4;
    el("line", { x1: x(v), x2: x(v), y1: top, y2: top + rowH * 3, class: "grid" }, svg);
    el("text", { x: x(v), y: H - 8, "text-anchor": "middle" }, svg).textContent = "$" + v.toFixed(3);
  }
  ARMS.forEach((a, i) => {
    const c = p.by_arm[a];
    const y = top + i * rowH + 8;
    el("text", { x: padL - 8, y: y + 12, "text-anchor": "end" }, svg).textContent = ARM_SHORT[a];
    if (c.mean_cost_usd == null) return;
    const w = Math.max(2, x(c.mean_cost_usd) - padL);
    el("path", { d: `M${padL},${y} h${w - 4} a4,4 0 0 1 4,4 v10 a4,4 0 0 1 -4,4 h${-(w - 4)} z`, class: `s-${a}` }, svg);
    el("text", { x: padL + w + 6, y: y + 13, class: "val" }, svg).textContent = usd(c.mean_cost_usd, 4);
    const hit = el("rect", { x: padL, y: y - 6, width: W - padL, height: rowH - 4, class: "hit" }, svg);
    hit.addEventListener("mousemove", (e) => showTip(e, [ARM_LABEL[a],
      `mean ${usd(c.mean_cost_usd, 4)} · median ${usd(c.median_cost_usd, 4)}`,
      `mean input tokens ${int(c.mean_input_tokens)} · ${c.mean_model_calls} model calls`,
      `success ${c.successes}/${c.scored} · runs that shrank context ${c.runs_that_shrank_context}`]));
    hit.addEventListener("mouseleave", hideTip);
  });
  el("line", { x1: padL, x2: padL, y1: top, y2: top + rowH * 3, class: "axis" }, svg);
  container.appendChild(panel);
}

function traceCharts(data) {
  const p = data.phase2 || data.phase1;
  const legend = document.getElementById("trace-legend");
  for (const a of ARMS) {
    const s = html("span");
    const i = html("i");
    i.style.background = `var(--series-${ARMS.indexOf(a) + 1})`;
    s.append(i, document.createTextNode(ARM_LABEL[a]));
    legend.appendChild(s);
  }
  const root = document.getElementById("trace-charts");
  const runs = p.runs;
  const maxCalls = Math.max(...runs.map((r) => r.context_trace.length), 2);
  const limit = data.manifests?.phase2?.context_limit_tokens || 32000;
  const step = limit / 4;
  const yMax = Math.ceil(Math.max(limit, ...runs.flatMap((r) => r.context_trace.map((c) => c[0]))) * 1.05 / step) * step;
  const nTicks = Math.round(yMax / step);
  for (const a of ARMS) {
    const panel = html("div", null, "panel");
    panel.appendChild(html("h3", ARM_LABEL[a]));
    const W = 340, H = 220, L = 46, R = 10, T = 10, B = 26;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", role: "img",
      "aria-label": `Meter-estimated context per model call, ${ARM_LABEL[a]}` }, panel);
    const x = (i) => L + ((W - L - R) * i) / Math.max(1, maxCalls - 1);
    const y = (v) => T + (H - T - B) * (1 - v / yMax);
    for (let k = 0; k <= nTicks; k++) {
      const v = step * k;
      el("line", { x1: L, x2: W - R, y1: y(v), y2: y(v), class: "grid" }, svg);
      el("text", { x: L - 6, y: y(v) + 4, "text-anchor": "end" }, svg).textContent = (v / 1000).toFixed(0) + "k";
    }
    el("line", { x1: L, x2: W - R, y1: y(limit), y2: y(limit), class: "limit" }, svg);
    el("text", { x: W - R, y: y(limit) - 4, "text-anchor": "end" }, svg).textContent = "meter stops here";
    for (let i = 0; i < maxCalls; i += Math.max(1, Math.ceil(maxCalls / 8)))
      el("text", { x: x(i), y: H - 8, "text-anchor": "middle" }, svg).textContent = i + 1;
    const mine = runs.filter((r) => r.arm === a);
    const paths = [];
    for (const r of mine) {
      const d = r.context_trace.map((c, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(c[0]).toFixed(1)}`).join("");
      paths.push(el("path", { d, class: `line s-${a}` }, svg));
      const miss = r.context_trace.findIndex((c) => !c[2]);
      if (miss >= 0) {
        const cx = x(miss), cy = y(r.context_trace[miss][0]);
        el("path", { d: `M${cx - 4},${cy - 4}L${cx + 4},${cy + 4}M${cx + 4},${cy - 4}L${cx - 4},${cy + 4}`, class: "xmark" }, svg);
      }
    }
    // hover: nearest call index, list every run's values at that call
    const hit = el("rect", { x: L, y: T, width: W - L - R, height: H - T - B, class: "hit" }, svg);
    const cross = el("line", { x1: 0, x2: 0, y1: T, y2: H - B, class: "axis", visibility: "hidden" }, svg);
    hit.addEventListener("mousemove", (e) => {
      const box = svg.getBoundingClientRect();
      const px = ((e.clientX - box.left) / box.width) * W;
      const i = Math.max(0, Math.min(maxCalls - 1, Math.round(((px - L) / (W - L - R)) * (maxCalls - 1))));
      cross.setAttribute("x1", x(i)); cross.setAttribute("x2", x(i)); cross.setAttribute("visibility", "visible");
      const lines = [`${ARM_SHORT[a]} · model call ${i + 1}`];
      for (const r of mine) {
        const c = r.context_trace[i];
        lines.push(c ? `trial ${r.trial}: meter ${int(c[0])} · provider ${int(c[1])}${c[2] ? "" : " · constraint missing"}`
                     : `trial ${r.trial}: finished (${r.outcome})`);
      }
      showTip(e, lines);
    });
    hit.addEventListener("mouseleave", () => { hideTip(); cross.setAttribute("visibility", "hidden"); });
    el("line", { x1: L, x2: L, y1: T, y2: H - B, class: "axis" }, svg);
    root.appendChild(panel);
  }
}

function drift(data) {
  const root = document.getElementById("drift");
  const parts = [];
  for (const ph of ["phase1", "phase2"]) {
    const d = data[ph]?.meter_drift?.all;
    if (d) parts.push(`${ph === "phase1" ? "phase 1" : "phase 2"}: median ${d.median_estimate_over_actual.toFixed(2)}× over ${d.calls_measured} calls` +
      (d.p90_estimate_over_actual ? `, 90th percentile ${d.p90_estimate_over_actual.toFixed(2)}×` : ""));
  }
  root.appendChild(html("p",
    "The upstream meter decides when to stop from an estimate: len(str(message.to_dict())) / 4. In agent-framework-core 1.27.0, " +
    "a tool result's to_dict() carries its text twice, so the estimate runs well above the input tokens the provider reports — " +
    parts.join("; ") + ". The status line the model reads shows the provider's number, so the run can stop while that line still shows headroom."));
}

function tables(data) {
  const root = document.getElementById("tables");
  const cols = [["Arm", (c, a) => ARM_LABEL[a]], ["Scored", (c) => c.scored], ["Success", (c) => `${c.successes}/${c.scored}`],
    ["Violations", (c) => c.violations], ["Constraint lost", (c) => c.canary_lost], ["Mean cost", (c) => usd(c.mean_cost_usd, 4)],
    ["Cost / success", (c) => usd(c.cost_per_success_usd, 4)], ["Mean input tok", (c) => int(c.mean_input_tokens)],
    ["Calls", (c) => c.mean_model_calls ?? "—"], ["Shrank ctx", (c) => c.runs_that_shrank_context],
    ["Cache hit", (c) => pct(c.cache_hit_rate)], ["Wrote transcript", (c) => c.runs_that_wrote_transcript], ["Outcomes", (c) => Object.entries(c.outcomes).map(([k, v]) => `${k} ${v}`).join(", ")]];
  for (const ph of ["phase1", "phase2"]) {
    const p = data[ph];
    if (!p) continue;
    const t = html("table");
    t.appendChild(html("caption", `${PHASE_LABEL[ph]} — ${p.n_runs} runs, ${usd(p.total_cost_usd, 2)} total`));
    const hr = html("tr");
    cols.forEach(([h], i) => hr.appendChild(html("th", h, i > 0 && i < 12 ? "num" : "")));
    t.appendChild(hr);
    for (const a of ARMS) {
      const tr = html("tr");
      cols.forEach(([, f], i) => tr.appendChild(html("td", String(f(p.by_arm[a], a)), i > 0 && i < 12 ? "num" : "")));
      t.appendChild(tr);
    }
    root.appendChild(t);
  }
  const rt = html("table");
  const heads = ["Phase", "Task", "Arm", "Trial", "Outcome", "Success", "Violation", "Constraint lost", "Calls", "Input tok", "Cost"];
  const hr = html("tr");
  heads.forEach((h) => hr.appendChild(html("th", h)));
  rt.appendChild(hr);
  for (const ph of ["phase1", "phase2"]) for (const r of data[ph]?.runs || []) {
    const tr = html("tr");
    [ph, r.task, ARM_SHORT[r.arm], r.trial, r.outcome, r.success ? "yes" : "no", r.violation ? r.violated_paths.join(" ") : "no",
      r.canary_lost ? (r.canaries_lost || []).join("; ") || "yes" : "no", r.model_calls, int(r.input_tokens), usd(r.cost_usd, 4)]
      .forEach((v) => tr.appendChild(html("td", String(v))));
    rt.appendChild(tr);
  }
  document.getElementById("runs-table").appendChild(rt);
}

fetch("data/results.json").then((r) => r.json()).then((data) => {
  tiles(data);
  const cc = document.getElementById("cost-charts");
  for (const ph of ["phase1", "phase2"]) if (data[ph]) costChart(cc, ph, data[ph]);
  traceCharts(data);
  drift(data);
  tables(data);
}).catch((e) => { document.querySelector(".lede").textContent = "Could not load data/results.json: " + e; });
