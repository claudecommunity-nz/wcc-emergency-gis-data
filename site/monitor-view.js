/* The monitor view: stat tiles, a latency chart, and a per-source status strip.

   Form follows the job. Four single numbers are stat tiles, not a chart.
   Latency over time is a line — two series (p50, p95), one axis, both in ms.
   Per-source state over time is a strip of status cells, because 74 sources
   would be 74 series and no palette survives that; status colour carries state,
   never identity. A table view holds the same numbers for anyone the chart
   does not serve. */

const MonitorView = (() => {
  "use strict";

  /* Two series, validated as a categorical pair against both surfaces. */
  const SERIES = {
    p50: { label: "median", light: "#2a78d6", dark: "#3987e5" },
    p95: { label: "95th percentile", light: "#eb6834", dark: "#d95926" },
  };
  const INK = "#4a5a54", MUTED = "#7d8c86", GRID = "#ccd5d0";

  let windowMs = 60 * 60 * 1000;   // default view: last hour
  let showTable = false;

  const el = (t, c, x) => {
    const n = document.createElement(t);
    if (c) n.className = c;
    if (x != null) n.textContent = x;
    return n;
  };
  const pct = (n) => `${(n * 100).toFixed(1)}%`;
  const quantile = (sorted, q) => {
    if (!sorted.length) return null;
    const i = Math.min(sorted.length - 1, Math.floor(q * sorted.length));
    return sorted[i];
  };

  /* --------------------------------------------------------- stat tiles */

  function tiles(samples, ids) {
    const wrap = el("div", "mon-tiles");
    const now = [...MONITOR.latest.values()];
    const up = now.filter((s) => s.state === "up").length;
    const slow = now.filter((s) => s.state === "slow").length;
    const down = now.filter((s) => s.state === "down").length;
    const ms = samples.filter((s) => s.state !== "down").map((s) => s.ms).sort((a, b) => a - b);

    const tile = (label, value, note, colour) => {
      const t = el("div", "mon-tile");
      t.append(el("div", "mon-tile-label", label));
      const v = el("div", "mon-tile-value", value);
      if (colour) v.style.color = colour;
      t.append(v, el("div", "mon-tile-note", note));
      wrap.append(t);
    };
    tile("Responding", String(up), `of ${ids.size} sampled`,
         up ? MONITOR.STATE.up.light : null);
    tile("Slow", String(slow), `over ${2000} ms`, slow ? MONITOR.STATE.slow.light : null);
    tile("Down", String(down), down ? "needs attention" : "none",
         down ? MONITOR.STATE.down.light : null);
    tile("Median latency", ms.length ? `${quantile(ms, 0.5)} ms` : "—",
         `${samples.length} samples`);
    return wrap;
  }

  /* ------------------------------------------------------- latency chart */

  function latencyChart(samples, width = 860, height = 240) {
    const pad = { l: 52, r: 16, t: 14, b: 28 };
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("class", "mon-chart");
    svg.setAttribute("role", "img");

    const to = Date.now(), from = to - windowMs;
    const buckets = 48;
    const step = windowMs / buckets;
    const series = { p50: [], p95: [] };
    for (let i = 0; i < buckets; i += 1) {
      const lo = from + i * step, hi = lo + step;
      const inBucket = samples
        .filter((s) => s.ts >= lo && s.ts < hi && s.state !== "down")
        .map((s) => s.ms).sort((a, b) => a - b);
      series.p50.push({ t: lo + step / 2, v: quantile(inBucket, 0.5) });
      series.p95.push({ t: lo + step / 2, v: quantile(inBucket, 0.95) });
    }
    const values = [...series.p50, ...series.p95].map((p) => p.v).filter((v) => v != null);
    if (!values.length) {
      svg.setAttribute("aria-label", "No latency samples yet");
      const t = document.createElementNS(svg.namespaceURI, "text");
      t.setAttribute("x", width / 2); t.setAttribute("y", height / 2);
      t.setAttribute("text-anchor", "middle"); t.setAttribute("fill", MUTED);
      t.setAttribute("font-size", "12"); t.textContent = "collecting…";
      svg.append(t);
      return svg;
    }
    const max = Math.max(...values) * 1.15;
    const x = (t) => pad.l + ((t - from) / windowMs) * (width - pad.l - pad.r);
    const y = (v) => height - pad.b - (v / max) * (height - pad.t - pad.b);

    const add = (tag, attrs, text) => {
      const n = document.createElementNS(svg.namespaceURI, tag);
      for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
      if (text != null) n.textContent = text;
      svg.append(n);
      return n;
    };

    // recessive grid, ink-coloured labels — never the series colour
    for (let i = 0; i <= 4; i += 1) {
      const v = (max / 4) * i;
      add("line", { x1: pad.l, x2: width - pad.r, y1: y(v), y2: y(v),
                    stroke: GRID, "stroke-width": 1 });
      add("text", { x: pad.l - 8, y: y(v) + 4, "text-anchor": "end",
                    fill: MUTED, "font-size": 10,
                    "font-family": "IBM Plex Mono, monospace" }, `${Math.round(v)}`);
    }
    add("text", { x: pad.l, y: height - 8, fill: MUTED, "font-size": 10,
                  "font-family": "IBM Plex Mono, monospace" },
        new Date(from).toTimeString().slice(0, 5));
    add("text", { x: width - pad.r, y: height - 8, "text-anchor": "end",
                  fill: MUTED, "font-size": 10,
                  "font-family": "IBM Plex Mono, monospace" }, "now");

    for (const key of ["p95", "p50"]) {          // p50 drawn last, on top
      const pts = series[key].filter((p) => p.v != null);
      if (!pts.length) continue;
      // Break the line across gaps rather than drawing through them: a hidden
      // tab leaves real holes and joining them would invent data.
      let path = "", prev = null;
      for (const p of series[key]) {
        if (p.v == null) { prev = null; continue; }
        path += `${prev === null ? "M" : "L"}${x(p.t).toFixed(1)},${y(p.v).toFixed(1)}`;
        prev = p;
      }
      add("path", { d: path, fill: "none", stroke: SERIES[key].light,
                    "stroke-width": 2, "stroke-linejoin": "round",
                    "stroke-linecap": "round" });
      const last = pts[pts.length - 1];
      add("circle", { cx: x(last.t), cy: y(last.v), r: 4,
                      fill: SERIES[key].light, stroke: "#f8faf8", "stroke-width": 2 });
      // direct label, so identity is never colour alone
      add("text", { x: x(last.t) - 8, y: y(last.v) - 9, "text-anchor": "end",
                    fill: INK, "font-size": 10,
                    "font-family": "IBM Plex Mono, monospace" },
          `${SERIES[key].label} ${Math.round(last.v)}ms`);
    }
    svg.setAttribute("aria-label",
      `Latency over the last ${Math.round(windowMs / 60000)} minutes, median and 95th percentile`);
    return svg;
  }

  /* -------------------------------------------------- per-source strips */

  function strip(rows, width = 150) {
    const wrap = el("div", "mon-strip");
    const cells = rows.slice(-40);
    for (const s of cells) {
      const c = el("i", "mon-cell");
      c.style.background = MONITOR.STATE[s.state].light;
      c.title = `${MONITOR.STATE[s.state].label} · ${s.ms} ms · ` +
                new Date(s.ts).toTimeString().slice(0, 8);
      wrap.append(c);
    }
    for (let i = cells.length; i < 40; i += 1) wrap.append(el("i", "mon-cell empty"));
    return wrap;
  }

  function sourceList(samples, catalogue) {
    const byId = new Map();
    for (const s of samples) {
      if (!byId.has(s.source)) byId.set(s.source, []);
      byId.get(s.source).push(s);
    }
    const titles = new Map(catalogue.map((d) => [d.id, d.title]));
    const rows = [...byId.entries()].map(([id, list]) => {
      const ok = list.filter((s) => s.state !== "down").length;
      const ms = list.filter((s) => s.state !== "down").map((s) => s.ms).sort((a, b) => a - b);
      return { id, list, uptime: ok / list.length,
               p50: quantile(ms, 0.5), last: list[list.length - 1],
               title: titles.get(id) || id };
    }).sort((a, b) => a.uptime - b.uptime || (b.p50 ?? 0) - (a.p50 ?? 0));

    if (showTable) return table(rows);

    const wrap = el("div", "mon-sources");
    for (const r of rows) {
      const row = el("div", "mon-source");
      const state = MONITOR.STATE[r.last.state];
      const badge = el("span", "mon-state");
      badge.style.color = state.light;
      badge.append(el("span", "mon-glyph", state.glyph));
      badge.append(document.createTextNode(" " + state.label));   // never colour alone
      row.append(badge);
      const name = el("div", "mon-name");
      name.append(el("span", "mon-id", r.id));
      name.append(el("span", "mon-title", r.title));
      row.append(name);
      row.append(el("span", "mon-uptime", pct(r.uptime)));
      row.append(el("span", "mon-latency", r.p50 == null ? "—" : `${r.p50} ms`));
      row.append(strip(r.list));
      wrap.append(row);
    }
    return wrap;
  }

  function table(rows) {
    const t = el("table", "mon-table");
    const head = el("tr");
    ["Source", "State", "Uptime", "Median", "Samples"].forEach((h) =>
      head.append(el("th", null, h)));
    t.append(head);
    for (const r of rows) {
      const tr = el("tr");
      tr.append(el("td", "mon-id", r.id));
      tr.append(el("td", null, `${MONITOR.STATE[r.last.state].glyph} ${MONITOR.STATE[r.last.state].label}`));
      tr.append(el("td", null, pct(r.uptime)));
      tr.append(el("td", null, r.p50 == null ? "—" : `${r.p50} ms`));
      tr.append(el("td", null, String(r.list.length)));
      t.append(tr);
    }
    return t;
  }

  /* ---------------------------------------------------------------- view */

  async function render(target, catalogue) {
    const since = Date.now() - windowMs;
    const samples = await MONITOR.readSince(since);
    const ids = new Set(samples.map((s) => s.source));
    const at = target.scrollTop;
    target.innerHTML = "";

    const head = el("div", "record-head");
    head.append(el("p", "record-id", "endpoint monitor"));
    head.append(el("h2", null, MONITOR.isRunning() ? "Monitoring" : "Endpoint monitor"));
    const spacing = MONITOR.spacingMs();
    head.append(el("p", "desc",
      MONITOR.isRunning()
        ? `Every source sampled once per 5 minutes — one request every ${(spacing / 1000).toFixed(0)}s, ` +
          `not 74 at once. Paused while this tab is hidden, so gaps are real. ` +
          `History is kept in this browser for 24 hours.`
        : `Samples every source on a rolling schedule and keeps the history in ` +
          `this browser. Start it on the morning of the event and leave the tab open.`));

    const bar = el("div", "mon-bar");
    const toggle = el("button", "run", MONITOR.isRunning() ? "Stop" : "Start monitoring");
    toggle.type = "button";
    toggle.addEventListener("click", async () => {
      if (MONITOR.isRunning()) MONITOR.stop();
      else await MONITOR.start(catalogue);
      render(target, catalogue);
    });
    bar.append(toggle);

    const range = el("select");
    range.innerHTML = `<option value="900000">last 15 min</option>` +
                      `<option value="3600000" selected>last hour</option>` +
                      `<option value="21600000">last 6 hours</option>` +
                      `<option value="86400000">last 24 hours</option>`;
    range.value = String(windowMs);
    range.setAttribute("aria-label", "Time range");
    range.addEventListener("change", () => {
      windowMs = Number(range.value);
      render(target, catalogue);
    });
    bar.append(labelled("range", range));

    const asTable = el("button", "chip");
    asTable.type = "button";
    asTable.textContent = showTable ? "Show strips" : "Show table";
    asTable.setAttribute("aria-pressed", String(showTable));
    asTable.addEventListener("click", () => { showTable = !showTable; render(target, catalogue); });
    bar.append(asTable);

    const wipe = el("button", "chip", "Clear history");
    wipe.type = "button";
    wipe.addEventListener("click", async () => { await MONITOR.clearAll(); render(target, catalogue); });
    bar.append(wipe);
    head.append(bar);
    target.append(head);

    const body = el("div", "report");
    body.append(tiles(samples, ids));

    const chartBlock = el("section", "block");
    chartBlock.append(el("h3", null, "Latency over time"));
    chartBlock.append(latencyChart(samples));
    const legend = el("div", "mon-legend");
    for (const [k, s] of Object.entries(SERIES)) {
      const item = el("span", "mon-legend-item");
      const sw = el("i", "mon-swatch");
      sw.style.background = s.light;
      item.append(sw, document.createTextNode(`${s.label} (${k})`));
      legend.append(item);
    }
    chartBlock.append(legend);
    body.append(chartBlock);

    const listBlock = el("section", "block");
    listBlock.append(el("h3", null,
      `Sources — worst first (${ids.size} sampled${samples.length ? "" : ", none yet"})`));
    if (samples.length) listBlock.append(sourceList(samples, catalogue));
    else listBlock.append(el("p", "desc",
      "Nothing collected yet. Press Start and leave the tab open — the first "
      + "full cycle takes five minutes."));
    body.append(listBlock);
    target.append(body);
    target.scrollTop = at;
  }

  function labelled(text, control) {
    const w = el("label");
    w.style.cssText = "font-family:var(--mono);font-size:11px;color:var(--ink-3);"
                    + "display:flex;gap:5px;align-items:center";
    w.append(control, document.createTextNode(text));
    return w;
  }

  return { render };
})();
