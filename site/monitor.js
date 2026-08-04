/* Endpoint monitor — samples every source on a rolling schedule, keeps the
   history in IndexedDB, and charts uptime and latency.

   Two design points worth knowing before you change anything:

   1. It does NOT check all 74 sources every five minutes in a burst. It walks
      them one at a time, spacing checks so each source is sampled once per
      cycle — one request every four seconds or so instead of 74 at once. These
      are council servers, and at least one (NIWA) starts returning a spurious
      499 under concurrent load. A burst would measure our own rudeness.

   2. It pauses when the tab is hidden. A monitor left open in a background tab
      for a day would otherwise make tens of thousands of requests nobody reads.
      Gaps in the history are honest and are drawn as gaps.

   Status colour is never the only signal: every state ships with a glyph and a
   word, and the table view carries the same numbers for anyone who cannot use
   the chart at all. */

const MONITOR = (() => {
  "use strict";

  const CYCLE_MS = 5 * 60 * 1000;      // each source sampled once per cycle
  const RETAIN_MS = 24 * 60 * 60 * 1000;
  const SLOW_MS = 2000;                // over this and we call it slow, not down
  const DB_NAME = "wcc-endpoint-monitor";
  const STORE = "samples";

  /* Reserved status palette — never reused for a series, always with glyph and
     label. `warning` sits under 3:1 on the light surface by design, which is
     why the label and the table view are not optional. */
  const STATE = {
    up:   { label: "up",   glyph: "●", light: "#0ca30c", dark: "#0ca30c" },
    slow: { label: "slow", glyph: "▲", light: "#fab219", dark: "#fab219" },
    down: { label: "down", glyph: "✕", light: "#d03b3b", dark: "#d03b3b" },
  };

  let db = null;
  let sources = [];
  let timer = null;
  let cursor = 0;
  let running = false;
  const latest = new Map();            // id -> last sample

  /* ---------------------------------------------------------------- store */

  function open() {
    return new Promise((resolve, reject) => {
      const request = indexedDB.open(DB_NAME, 1);
      request.onupgradeneeded = () => {
        const store = request.result.createObjectStore(
          STORE, { keyPath: "key", autoIncrement: true });
        store.createIndex("ts", "ts");
        store.createIndex("source", "source");
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error);
    });
  }

  /* The view can render before anything has been started, so every entry point
     that touches storage opens it on demand rather than assuming start() ran. */
  async function ensure() {
    if (!db) db = await open();
    return db;
  }

  function put(sample) {
    return new Promise((resolve, reject) => {
      const tx = db.transaction(STORE, "readwrite");
      tx.objectStore(STORE).add(sample);
      tx.oncomplete = resolve;
      tx.onerror = () => reject(tx.error);
    });
  }

  async function readSince(since) {
    await ensure();
    return new Promise((resolve, reject) => {
      const out = [];
      const tx = db.transaction(STORE, "readonly");
      const range = IDBKeyRange.lowerBound(since);
      const cur = tx.objectStore(STORE).index("ts").openCursor(range);
      cur.onsuccess = () => {
        const c = cur.result;
        if (!c) return resolve(out);
        out.push(c.value);
        c.continue();
      };
      cur.onerror = () => reject(cur.error);
    });
  }

  async function prune() {
    const cutoff = Date.now() - RETAIN_MS;
    const tx = db.transaction(STORE, "readwrite");
    const cur = tx.objectStore(STORE).index("ts")
      .openCursor(IDBKeyRange.upperBound(cutoff));
    cur.onsuccess = () => {
      const c = cur.result;
      if (!c) return;
      c.delete();
      c.continue();
    };
  }

  async function clearAll() {
    await ensure();
    return new Promise((resolve) => {
      const tx = db.transaction(STORE, "readwrite");
      tx.objectStore(STORE).clear();
      tx.oncomplete = () => { latest.clear(); resolve(); };
    });
  }

  /* --------------------------------------------------------------- probing */

  function checkUrl(d) {
    const layer = d.defaultLayer != null ? d.defaultLayer : d.defaultChild;
    if (layer == null) return null;
    if (d.rasterOnly) {
      // A 16x16 image is the cheapest thing a raster service will answer.
      return `${d.serviceRoot}/export?${new URLSearchParams({
        bbox: "174.62,-41.36,174.94,-41.14", bboxSR: "4326", imageSR: "4326",
        size: "16,16", layers: `show:${layer}`, format: "png32",
        transparent: "true", f: "image" })}`;
    }
    // returnCountOnly is the cheapest feature request: no geometry, no rows.
    return `${d.serviceRoot}/${layer}/query?${new URLSearchParams({
      where: "1=1", returnCountOnly: "true", f: "json" })}`;
  }

  async function probe(d) {
    const url = checkUrl(d);
    const started = performance.now();
    if (!url) return { state: "down", ms: 0, note: "no layer resolvable" };
    try {
      if (d.rasterOnly) {
        await new Promise((ok, bad) => {
          const img = new Image();
          img.onload = ok;
          img.onerror = bad;
          img.src = url;
        });
        const ms = Math.round(performance.now() - started);
        return { state: ms > SLOW_MS ? "slow" : "up", ms, note: "image" };
      }
      const res = await fetch(url);
      const body = await res.json();
      const ms = Math.round(performance.now() - started);
      if (body && body.error) {
        return { state: "down", ms, note: `esri ${body.error.code ?? ""}`.trim() };
      }
      return { state: ms > SLOW_MS ? "slow" : "up", ms,
               note: typeof body.count === "number" ? `${body.count} features` : "ok" };
    } catch (err) {
      return { state: "down", ms: Math.round(performance.now() - started),
               note: String(err.message || err).slice(0, 40) };
    }
  }

  async function tick() {
    if (document.hidden || !sources.length) return;   // never poll unseen
    const d = sources[cursor % sources.length];
    cursor += 1;
    const result = await probe(d);
    const sample = { source: d.id, ts: Date.now(), ...result };
    latest.set(d.id, sample);
    try { await put(sample); } catch { /* history is best-effort */ }
    if (cursor % sources.length === 0) prune();
    document.dispatchEvent(new CustomEvent("monitor:sample", { detail: sample }));
  }

  /* ----------------------------------------------------------------- api */

  async function start(datasets) {
    await ensure();
    // Only sources that can actually be checked cheaply.
    sources = datasets.filter((d) => d.serviceRoot && !d.emptyService
                                     && checkUrl(d) !== null);
    if (running) return sources.length;
    running = true;
    const spacing = Math.max(1000, Math.round(CYCLE_MS / sources.length));
    timer = setInterval(tick, spacing);
    tick();
    return sources.length;
  }

  function stop() {
    clearInterval(timer);
    timer = null;
    running = false;
  }

  const isRunning = () => running;
  const spacingMs = () => (sources.length
    ? Math.max(1000, Math.round(CYCLE_MS / sources.length)) : 0);

  return { start, stop, isRunning, spacingMs, readSince, clearAll,
           latest, STATE, CYCLE_MS, RETAIN_MS,
           get sources() { return sources; } };
})();
