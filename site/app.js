/* Dataset explorer. Plain JS, no build step.
   Every request goes straight from the browser to the council services — they
   all send CORS headers, so there is no proxy and no backend.

   Layout contract: the record pane keeps a fixed shape. The media slot and the
   response body are always present at a fixed height, so running a query fills
   them in rather than pushing the page around. */

const HILLTOP = "https://hilltop.gw.govt.nz/Telemetry.hts";
const WELLINGTON = [174.62, -41.36, 174.94, -41.14];
const REGION = [174.2, -41.7, 176.4, -40.6];

let DATA = null;
let current = null;
let currentLayer = null;
let map = null;
let mapLayer = null;
const health = new Map();   // dataset id -> {state, detail}

const $ = (s) => document.querySelector(s);
const el = (tag, cls, text) => {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
};
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) =>
  ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

/* Which layer a request should hit: an explicit pick, the dataset's own layer,
   else the first real (non-group) child. */
const activeLayer = (d) =>
  currentLayer != null ? currentLayer
  : d.defaultLayer != null ? d.defaultLayer
  : d.defaultChild;

const isQueryable = (d) => !!d.serviceRoot && !d.emptyService;

/* ------------------------------------------------------------ request URLs */

function queryUrl(d, layer, { limit = 5, extent = "all", geometry = true } = {}) {
  const p = new URLSearchParams({
    where: "1=1", outFields: "*", outSR: "4326",
    returnGeometry: String(geometry), resultRecordCount: String(limit), f: "geojson",
  });
  if (extent !== "all") {
    p.set("geometry", (extent === "wgtn" ? WELLINGTON : REGION).join(","));
    p.set("geometryType", "esriGeometryEnvelope");
    p.set("inSR", "4326");
    p.set("spatialRel", "esriSpatialRelIntersects");
  }
  return `${d.serviceRoot}/${layer}/query?${p}`;
}

function exportUrl(d, layer, extent = "wgtn", size = "760,470") {
  const p = new URLSearchParams({
    bbox: (extent === "wgtn" ? WELLINGTON : REGION).join(","),
    bboxSR: "4326", imageSR: "4326", size,
    layers: `show:${layer}`, format: "png32", transparent: "true", f: "image",
  });
  return `${d.serviceRoot}/export?${p}`;
}

/* ------------------------------------------------------------ live gauges */

/* Hilltop needs %20 for spaces — a "+" is not decoded server-side. */
const hilltopUrl = (params) =>
  HILLTOP + "?" + Object.entries(params)
    .map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join("&");

async function hilltopLatest(site, measurement) {
  const res = await fetch(hilltopUrl({
    service: "Hilltop", request: "GetData", Site: site,
    Measurement: measurement, TimeInterval: "PT2H",
  }));
  const xml = new DOMParser().parseFromString(await res.text(), "text/xml");
  if (xml.querySelector("Error")) throw new Error(xml.querySelector("Error").textContent);
  const points = [...xml.querySelectorAll("E")];
  const last = points[points.length - 1];
  if (!last) throw new Error("no readings");

  // TimeInterval is "the last N records", NOT a time filter. A decommissioned
  // gauge answers happily with a reading from years ago, so a response is not
  // the same as a current response — check the timestamp before calling it live.
  const time = last.querySelector("T").textContent;
  const ageHours = (Date.now() - new Date(time).getTime()) / 3.6e6;
  return {
    value: parseFloat(last.querySelector("I1").textContent),
    time,
    stale: !(ageHours < 12),
    ageHours,
  };
}

async function loadGauges() {
  const wanted = [
    { site: "Hutt River at Taita Gorge", measurement: "Flow", label: "Taita Gorge", unit: "m³/s" },
    { site: "Hutt River at Kaitoke", measurement: "Flow", label: "Kaitoke", unit: "m³/s" },
    { site: "Akatarawa River at Cemetery", measurement: "Flow", label: "Akatarawa", unit: "m³/s" },
  ];
  const strip = $("#gauges");
  strip.innerHTML = "";
  const cells = wanted.map((w) => {
    const cell = el("div", "gauge pending");
    cell.append(el("span", "gauge-label", w.label), el("span", "gauge-value"));
    strip.append(cell);
    return cell;
  });
  const stamp = el("div", "gauge pending");
  stamp.append(el("span", "gauge-label", "fetched just now"), el("span", "gauge-value"));
  strip.append(stamp);

  let latest = null;
  await Promise.all(wanted.map(async (w, i) => {
    const slot = cells[i].querySelector(".gauge-value");
    try {
      const r = await hilltopLatest(w.site, w.measurement);
      if (r.stale) {
        // Show it, but never dressed up as a current reading.
        cells[i].classList.add("stale");
        slot.innerHTML = `${r.value.toLocaleString()}<span class="unit">${w.unit}</span>`;
        cells[i].querySelector(".gauge-label").textContent =
          `${w.label} · last reported ${r.time.slice(0, 10)}`;
      } else {
        slot.innerHTML = `${r.value.toLocaleString()}<span class="unit">${w.unit}</span>`;
        if (!latest || r.time > latest) latest = r.time;
      }
    } catch {
      slot.textContent = "—";
      cells[i].querySelector(".gauge-label").textContent = w.label + " · unavailable";
    }
    cells[i].classList.remove("pending");
  }));
  stamp.classList.remove("pending");
  stamp.querySelector(".gauge-value").innerHTML = latest
    ? `${esc(latest.replace("T", " ").slice(0, 16))}<span class="unit">NZST</span>`
    : `<span class="unit">no current readings</span>`;
}

/* ------------------------------------------------------------------ index */

const FILTERS = [
  { key: "queryable", label: "Queryable", test: (d) => d.featureQueryable && !d.rasterOnly },
  { key: "raster", label: "Raster", test: (d) => !!d.rasterOnly },
  { key: "wcc", label: "City", test: (d) => d.scope === "wcc" },
  { key: "regional", label: "Regional", test: (d) => d.scope === "regional" },
  { key: "national", label: "National", test: (d) => d.scope === "national" },
  { key: "flood", label: "Flood", test: (d) => d.theme === "flood" },
  { key: "earthquake", label: "Quake", test: (d) => d.theme === "earthquake" },
  { key: "problem", label: "Needs care", test: (d) => !!d.note },
];
const active = new Set();

function matches(d) {
  const q = $("#search").value.trim().toLowerCase();
  if (q) {
    const hay = [d.id, d.title, d.sheetName, d.description, d.themeLabel, d.preparedBy]
      .join(" ").toLowerCase();
    if (!hay.includes(q)) return false;
  }
  return [...active].every((k) => FILTERS.find((f) => f.key === k).test(d));
}

function renderList() {
  const list = $("#list");
  const keepScroll = list.scrollTop;
  list.innerHTML = "";
  const shown = DATA.datasets.filter(matches);

  $("#tally").textContent =
    `${shown.length} of ${DATA.datasets.length} · ` +
    `${shown.filter((d) => d.featureQueryable && !d.rasterOnly).length} queryable · ` +
    `${shown.filter((d) => d.rasterOnly).length} raster`;

  for (const d of shown) {
    const row = el("button", "row");
    row.type = "button";
    row.setAttribute("aria-current", d.id === current?.id);

    const main = el("div", "row-main");
    main.append(el("span", "row-id", d.id), el("span", "row-title", d.title));
    const bits = [d.scope];
    if (d.rasterOnly) bits.push("raster");
    else if (d.needsLayerChoice) bits.push("pick a layer");
    else if (!isQueryable(d)) bits.push(d.access.length ? "other route" : "reference");
    main.append(el("span", "row-meta", bits.join(" · ")));

    const dot = el("span", "dot");
    const h = health.get(d.id);
    if (h) dot.classList.add(h.state);
    dot.title = h ? h.detail : "";

    row.append(main, dot);
    row.addEventListener("click", () => select(d.id));
    list.append(row);
  }
  if (!shown.length) list.append(el("p", "empty", "Nothing matches."));
  list.scrollTop = keepScroll;
}

/* ----------------------------------------------------------------- record */

function select(id) {
  current = DATA.datasets.find((d) => d.id === id);
  currentLayer = null;
  location.hash = id;
  renderList();
  renderRecord();
  $("#record").scrollTop = 0;
}

function renderRecord() {
  const d = current;
  const r = $("#record");
  // The console is rebuilt, so any live map is now on a detached node.
  if (map) { map.remove(); map = null; mapLayer = null; }
  r.innerHTML = "";

  /* head — sticky, and deliberately short: identity and status only. The
     description lives in the scrolling body, because some run to a thousand
     characters and would otherwise pin a wall of text over the viewport. */
  const head = el("div", "record-head");
  head.append(el("p", "record-id", d.id), el("h2", null, d.title));

  const badges = el("div", "badges");
  const add = (t, c) => badges.append(el("span", "badge " + (c || ""), t));
  if (isQueryable(d) && !d.rasterOnly) add("queryable", "live");
  if (d.rasterOnly) add("raster · image only", "group");
  if (!isQueryable(d) && d.access.length) add("other route", "group");
  if (d.emptyService) add("publishes no layers", "dead");
  if (d.status === "item_not_public") add("not public", "dead");
  if (d.status === "item_unresolved") add("dead link", "dead");
  if (d.status === "no_url") add("no link in sheet", "dead");
  if (d.geometryType) add(d.geometryType.replace("esriGeometry", ""));
  if (d.wkid) add("EPSG:" + d.wkid);
  if (d.themeLabel) add(d.themeLabel);
  head.append(badges);
  r.append(head);

  if (d.description) r.append(block(null, describe(d.description)));

  if (d.note) {
    const note = el("div", "note");
    note.innerHTML = `<strong>Worth knowing.</strong> ${esc(d.note)}`;
    const goto = d.alternative || d.useInstead;
    if (goto) note.innerHTML += ` <a href="#${esc(goto)}">Use ${esc(goto)} instead →</a>`;
    r.append(block(null, note));
  }

  // Two columns on a wide screen: the interactive console on the right where
  // it is visible without scrolling, reference material on the left.
  const cols = el("div", "record-cols");
  const main = el("div", "col-main");
  const side = el("div", "col-side");
  cols.append(main, side);
  r.append(cols);

  /* layer picker */
  if (d.children.length) {
    const wrap = el("div", "children");
    for (const c of d.children) {
      const kind = c.type === "Raster Layer" ? " · raster"
                 : c.type === "Group Layer" ? " · group" : "";
      const b = el("button", "child" + (c.type === "Raster Layer" ? " raster" : ""),
                   `${c.id} · ${c.name}${kind}`);
      b.type = "button";
      b.disabled = c.type === "Group Layer";
      b.setAttribute("aria-pressed", activeLayer(d) === c.id);
      b.addEventListener("click", () => { currentLayer = c.id; renderRecord(); });
      wrap.append(b);
    }
    side.append(block(d.needsLayerChoice
      ? `Pick a layer — ${d.children.length} available` : "Layers", wrap));
  }

  /* console */
  if (isQueryable(d)) {
    side.append(block(d.rasterOnly ? "Render this layer" : "Run a query",
                      d.rasterOnly ? rasterConsole(d) : queryConsole(d)));
  } else if (d.useInstead && !d.access.length) {
    const p = el("p", "desc");
    p.innerHTML = `The data behind this row is published separately — ` +
      `<a href="#${esc(d.useInstead)}">open ${esc(d.useInstead)}</a>.`;
    side.append(block("Where the data is", p));
  } else if (d.access.length) {
    side.append(block("How to get this data", accessList(d)));
  } else {
    side.append(block("Run a query", el("p", "desc", d.emptyService
      ? "This service is published but contains no layers, so there is nothing to request."
      : "This isn't a queryable service — the note above says where the data actually lives.")));
  }

  /* reference material */
  main.append(block("What comes back", responseShape(d)));
  if (d.fields.length) main.append(block(`Fields — ${d.fields.length}`, fieldTable(d.fields)));

  /* provenance */
  const facts = el("dl", "facts");
  const fact = (k, v) => {
    if (v == null || v === "") return;
    const f = el("div", "fact");
    f.append(el("dt", null, k), el("dd", null, String(v)));
    facts.append(f);
  };
  fact("Authority", d.authority);
  fact("Prepared by", d.preparedBy);
  fact("Year", d.year);
  fact("Coverage", d.coverage);
  fact("Layer type", d.layerType);
  fact("Max per request", d.maxRecordCount);
  fact("Spreadsheet row", d.sourceRow);
  main.append(block("Provenance", facts));

  if (d.sheetName && d.sheetName !== d.title) {
    const p = el("p", "desc");
    p.innerHTML = `The spreadsheet calls this <strong>${esc(d.sheetName)}</strong>.` +
      (d.nameNote ? " " + esc(d.nameNote) : "");
    main.append(block(null, p));
  }

  if (d.serviceRoot || d.sheetUrl) {
    const shownUrl = d.serviceRoot
      ? d.serviceRoot + (activeLayer(d) != null ? "/" + activeLayer(d) : "")
      : d.sheetUrl;
    main.append(block("Endpoint", el("div", "endpoint", shownUrl)));
  }

  main.append(block("Same thing in Python", el("pre", "snippet", pythonFor(d))));
}

/* Long source descriptions are clamped, with a toggle — the useful ones are
   two sentences, but a few carry an entire methodology paragraph. */
function describe(text) {
  const wrap = el("div");
  const p = el("p", "desc clamped", text);
  wrap.append(p);
  if (text.length > 320) {
    const more = el("button", "more", "Show more");
    more.type = "button";
    more.addEventListener("click", () => {
      const open = p.classList.toggle("clamped");
      more.textContent = open ? "Show more" : "Show less";
    });
    wrap.append(more);
  } else {
    p.classList.remove("clamped");
  }
  return wrap;
}

/* Not everything is an ArcGIS feature query. Several datasets are reachable
   through a WFS, a bulk file, or another API — show those rather than a dead end. */
function accessList(d) {
  const wrap = el("div");
  for (const a of d.access) {
    const row = el("div", "route");
    row.append(el("span", "route-kind", a.kind.replace(/_/g, " ")));
    row.append(el("p", "route-label", a.label));
    const looksLikeUrl = /^https?:\/\//.test(a.url);
    if (looksLikeUrl) {
      const link = el("a", "route-url", a.url);
      link.href = a.url;
      link.target = "_blank";
      link.rel = "noopener";
      row.append(link);
    } else {
      row.append(el("code", "route-url", a.url));
    }
    wrap.append(row);
  }
  if (d.licence) wrap.append(el("p", "desc", "Licence: " + d.licence));
  return wrap;
}

function block(title, node) {
  const s = el("section", "block");
  if (title) s.append(el("h3", null, title));
  s.append(node);
  return s;
}

/* --------------------------------------------------- data types / shape */

function responseShape(d) {
  const pre = el("pre", "shape");
  if (!isQueryable(d)) {
    pre.textContent = "No service response — this row points at a web page or a document.";
    return pre;
  }
  if (d.rasterOnly) {
    pre.innerHTML =
      `<span class="key">Content-Type</span>: image/png\n\n` +
      `<span class="t">A raster layer is a grid of values, not features. The service\n` +
      `returns a rendered PNG for the bounding box you ask for — there are no\n` +
      `rows, no fields and no geometry to read.</span>`;
    return pre;
  }
  const geom = (d.geometryType || "esriGeometryPolygon").replace("esriGeometry", "");
  const sample = d.fields.slice(0, 4);
  pre.innerHTML =
    `<span class="key">Content-Type</span>: application/geo+json\n\n` +
    `{\n` +
    `  <span class="key">"type"</span>: "FeatureCollection",\n` +
    `  <span class="key">"features"</span>: [\n` +
    `    {\n` +
    `      <span class="key">"type"</span>: "Feature",\n` +
    `      <span class="key">"geometry"</span>: { "type": "${esc(geom)}", "coordinates": […] }` +
    `  <span class="t">← WGS84 lon/lat</span>\n` +
    `      <span class="key">"properties"</span>: {\n` +
    (sample.length
      ? sample.map((f) => `        <span class="key">"${esc(f.name)}"</span>: ` +
                          `<span class="t">${esc(f.type || "?")}</span>`).join(",\n")
      : `        <span class="t">no field list published</span>`) +
    (d.fields.length > sample.length
      ? `,\n        <span class="t">… ${d.fields.length - sample.length} more fields</span>\n`
      : "\n") +
    `      }\n    }\n  ]\n}`;
  return pre;
}

function fieldTable(fields) {
  const wrap = el("div", "fields-scroll");
  const t = el("table", "fields");
  const head = el("tr");
  head.append(el("th", null, "Field"), el("th", null, "Type"));
  t.append(head);
  for (const f of fields) {
    const tr = el("tr");
    tr.append(el("td", "name", f.name), el("td", "type", f.type || "—"));
    t.append(tr);
  }
  wrap.append(t);
  return wrap;
}

function pythonFor(d) {
  const layer = activeLayer(d);
  const lyr = layer != null && layer !== d.defaultLayer ? `, layer=${layer}` : "";
  if (!isQueryable(d)) return `import wcc_gis\n\nwcc_gis.get('${d.id}')   # metadata only`;
  if (d.rasterOnly) {
    return `# ${d.id} is a raster layer — there are no features to read.\n` +
           `# Ask the service to draw it:\n#   ${exportUrl(d, layer ?? 0)}`;
  }
  return `import wcc_gis\n\nwcc_gis.info('${d.id}')\n` +
         `rows = wcc_gis.features('${d.id}'${lyr}, limit=5)\n` +
         `gj = wcc_gis.geojson('${d.id}'${lyr}, bbox=wcc_gis.WELLINGTON)`;
}

/* --------------------------------------------------------------- consoles */

function consoleShell(d, controls, idleText, mediaText) {
  const box = el("div", "console");
  const bar = el("div", "console-bar");
  controls.forEach((c) => bar.append(c));
  const readout = el("div", "readout");
  const media = el("div", "media");
  media.append(el("div", "placeholder", mediaText));
  const payload = el("pre", "payload idle", idleText);
  box.append(bar, readout, media, payload);
  return { box, readout, media, payload };
}

function queryConsole(d) {
  const run = el("button", "run", "Run query");
  run.type = "button";
  const limit = el("input");
  limit.type = "number"; limit.value = "5"; limit.min = "1"; limit.max = "50";
  limit.setAttribute("aria-label", "Number of features");
  const extent = el("select");
  extent.innerHTML = `<option value="all">Anywhere</option>` +
                     `<option value="wgtn">Wellington only</option>`;
  extent.setAttribute("aria-label", "Spatial filter");

  const { box, readout, media, payload } = consoleShell(
    d, [run, labelled("features", limit), labelled("extent", extent)],
    "the response body will appear here", "the map appears here");

  const layer = activeLayer(d);
  readout.innerHTML = layer == null
    ? `<span class="err">Pick a layer above first</span> — this endpoint is a whole service.`
    : `<span class="t">ready</span> · layer <code>${layer}</code> · sends ` +
      `<code>outSR=4326&amp;f=geojson</code> straight to the service`;

  run.addEventListener("click", async () => {
    const lyr = activeLayer(d);
    if (lyr == null) { readout.innerHTML = `<span class="err">Pick a layer above first.</span>`; return; }
    run.disabled = true;
    const t0 = performance.now();
    const url = queryUrl(d, lyr, { limit: limit.value, extent: extent.value });
    readout.innerHTML = `<span class="t">GET</span> …/${lyr}/query<br><span class="t">waiting…</span>`;
    try {
      const res = await fetch(url);
      const body = await res.json();
      if (body.error) throw new Error(`ArcGIS ${body.error.code}: ${body.error.message}`);
      const feats = body.features || [];
      const ms = Math.round(performance.now() - t0);
      readout.innerHTML =
        `<span class="t">GET</span> <a href="${esc(url)}" target="_blank" rel="noopener">…/${lyr}/query</a><br>` +
        `<span class="ok">${res.status} OK</span> · ${feats.length} feature${feats.length === 1 ? "" : "s"} · ${ms} ms` +
        (feats.length ? "" : ` · <span class="t">nothing matched — try Anywhere</span>`);
      payload.classList.remove("idle");
      payload.innerHTML = highlight(JSON.stringify(trim(body), null, 2));
      drawMap(media, body);
      health.set(d.id, { state: feats.length ? "ok" : "skip", detail: `${feats.length} features` });
      renderList();
    } catch (err) {
      readout.innerHTML = `<span class="err">failed — ${esc(err.message)}</span>`;
      payload.classList.add("idle");
      payload.textContent = "no response";
      health.set(d.id, { state: "fail", detail: err.message });
      renderList();
    } finally { run.disabled = false; }
  });

  return box;
}

function rasterConsole(d) {
  const run = el("button", "run", "Render image");
  run.type = "button";
  const extent = el("select");
  extent.innerHTML = `<option value="wgtn">Wellington</option>` +
                     `<option value="region">Wider region</option>`;
  extent.setAttribute("aria-label", "Extent");

  const { box, readout, media } = consoleShell(
    d, [run, labelled("extent", extent)],
    "raster layers return an image, not a body", "the rendered image appears here");

  readout.innerHTML = `<span class="t">This is a raster layer</span> — a grid of values, ` +
    `not features. Ask the service to draw it.`;

  run.addEventListener("click", () => {
    const lyr = activeLayer(d);
    if (lyr == null) { readout.innerHTML = `<span class="err">Pick a layer above first.</span>`; return; }
    run.disabled = true;
    const t0 = performance.now();
    const url = exportUrl(d, lyr, extent.value);
    readout.innerHTML = `<span class="t">GET</span> …/export layer ${lyr}<br><span class="t">drawing…</span>`;

    const img = new Image();
    img.alt = `${d.title} rendered by the map service`;
    img.onload = () => {
      readout.innerHTML =
        `<span class="t">GET</span> <a href="${esc(url)}" target="_blank" rel="noopener">…/export</a><br>` +
        `<span class="ok">image returned</span> · layer ${lyr} · ${img.naturalWidth}×${img.naturalHeight} · ` +
        `${Math.round(performance.now() - t0)} ms`;
      media.innerHTML = "";
      media.append(img);
      health.set(d.id, { state: "ok", detail: "image returned" });
      renderList();
      run.disabled = false;
    };
    img.onerror = () => {
      readout.innerHTML = `<span class="err">the service did not return an image</span>`;
      health.set(d.id, { state: "fail", detail: "no image" });
      renderList();
      run.disabled = false;
    };
    img.src = url;
  });

  return box;
}

function labelled(text, control) {
  const w = el("label");
  w.style.cssText = "font-family:var(--mono);font-size:11px;color:var(--ink-3);" +
                    "display:flex;gap:5px;align-items:center";
  w.append(control, document.createTextNode(text));
  return w;
}

/* Long coordinate rings are most of a response — keep the panel readable. */
function trim(body) {
  const copy = JSON.parse(JSON.stringify(body));
  for (const f of copy.features || []) {
    const g = f.geometry;
    if (!g) continue;
    const pairs = JSON.stringify(g.coordinates || []).match(/\[/g)?.length || 0;
    if (pairs > 12) g.coordinates = `«${pairs} coordinate pairs — truncated for display»`;
  }
  return copy;
}

function highlight(json) {
  return esc(json)
    .replace(/&quot;([^&]+)&quot;(\s*:)/g, '<span class="key">"$1"</span>$2')
    .replace(/: (&quot;[^&]*&quot;)/g, ': <span class="s">$1</span>')
    .replace(/: (-?\d+\.?\d*)/g, ': <span class="n">$1</span>');
}

function drawMap(media, geojson) {
  const hasGeom = (geojson.features || []).some((f) => f.geometry);
  media.innerHTML = "";
  if (!hasGeom) {
    media.append(el("div", "placeholder", "this response has no geometry to plot"));
    return;
  }
  // Wait for layout: Leaflet reads the container size at construction, and a
  // zero-size box gives a broken viewport with tiles that never load.
  requestAnimationFrame(() => {
    if (map) { map.remove(); map = null; }
    map = L.map(media, { scrollWheelZoom: false });
    L.tileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png", {
      attribution: "&copy; OpenStreetMap &copy; CARTO", maxZoom: 19,
    }).addTo(map);
    map.setView([-41.29, 174.78], 11);
    map.invalidateSize();
    mapLayer = L.geoJSON(geojson, {
      style: { color: "#b8420f", weight: 2, fillColor: "#b8420f", fillOpacity: 0.15 },
      pointToLayer: (f, ll) => L.circleMarker(ll, { radius: 5, color: "#b8420f", fillOpacity: 0.8 }),
    }).addTo(map);
    const b = mapLayer.getBounds();
    if (b.isValid()) map.fitBounds(b, { padding: [24, 24], maxZoom: 14 });
  });
}

/* -------------------------------------------------------- endpoint check */

/* Some hosts (NIWA) throttle concurrent requests and answer 499 "Token
   Required" rather than a rate-limit code. One retry after a pause tells a
   genuinely dead endpoint apart from a briefly busy one. */
async function checkOne(d, attempt = 1) {
  const result = await checkOnce(d);
  if (result.state === "fail" && attempt < 2) {
    await new Promise((r) => setTimeout(r, 1200));
    return checkOne(d, attempt + 1);
  }
  return result;
}

async function checkOnce(d) {
  if (!isQueryable(d)) {
    return { state: "skip",
             detail: d.access.length ? `${d.access.length} non-ArcGIS route(s) — see record`
                    : d.useInstead ? `published as ${d.useInstead}`
                    : "not a service" };
  }
  const layer = d.defaultLayer != null ? d.defaultLayer : d.defaultChild;
  if (layer == null) return { state: "skip", detail: "no layer resolvable" };
  const t0 = performance.now();
  try {
    if (d.rasterOnly) {
      await new Promise((ok, bad) => {
        const img = new Image();
        img.onload = ok; img.onerror = bad;
        img.src = exportUrl(d, layer, "wgtn", "16,16");
      });
      return { state: "ok", detail: `image · ${Math.round(performance.now() - t0)} ms` };
    }
    const res = await fetch(queryUrl(d, layer, { limit: 1, geometry: false }));
    const body = await res.json();
    if (body.error) return { state: "fail", detail: `esri ${body.error.code}` };
    const n = (body.features || []).length;
    return { state: n ? "ok" : "skip",
             detail: `${n} feature${n === 1 ? "" : "s"} · ${Math.round(performance.now() - t0)} ms` };
  } catch (err) {
    return { state: "fail", detail: String(err.message).slice(0, 60) };
  }
}

async function checkAll() {
  const btn = $("#check-all");
  btn.disabled = true;
  const targets = DATA.datasets;
  health.clear();
  targets.forEach((d) => health.set(d.id, { state: "busy", detail: "checking…" }));
  renderList();
  renderReport(0, targets.length);

  let done = 0;
  // Sixty-eight results arriving in bursts would repaint the table constantly.
  // Coalesce to one repaint per frame.
  let queued = false;
  const paint = () => {
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      renderReport(done, targets.length);
      renderList();
    });
  };

  const queue = [...targets];
  // Four at a time — quick enough to be useful, and gentle enough that council
  // servers do not start throttling and reporting false failures.
  await Promise.all(Array.from({ length: 4 }, async () => {
    while (queue.length) {
      const d = queue.shift();
      health.set(d.id, await checkOne(d));
      done += 1;
      paint();
    }
  }));
  btn.disabled = false;
  renderReport(targets.length, targets.length);
}

function renderReport(done, total) {
  const r = $("#record");
  const at = r.scrollTop;
  r.innerHTML = "";

  const head = el("div", "record-head");
  head.append(el("p", "record-id", "endpoint check"),
              el("h2", null, done < total ? "Checking every endpoint…" : "Endpoint check"));
  head.append(el("p", "desc",
    "One request per dataset, four at a time, straight from your browser. " +
    "Feature layers get a one-row query; raster layers get a 16×16 image. " +
    "Anything that fails is retried once — some hosts throttle bursts."));
  r.append(head);

  const wrap = el("div", "report");
  const bar = el("div", "progress");
  const fill = el("span");
  fill.style.width = `${Math.round((done / total) * 100)}%`;
  bar.append(fill);
  wrap.append(bar);

  const counts = { ok: 0, fail: 0, skip: 0, busy: 0 };
  for (const v of health.values()) counts[v.state] = (counts[v.state] || 0) + 1;

  const summary = el("dl", "report-summary");
  const stat = (k, v) => {
    const box = el("div");
    box.append(el("dt", null, k), el("dd", null, String(v)));
    summary.append(box);
  };
  stat("checked", `${done}/${total}`);
  stat("responding", counts.ok);
  stat("failed", counts.fail);
  stat("no rows / n-a", counts.skip);
  wrap.append(summary);

  const t = el("table", "status");
  const hr = el("tr");
  hr.append(el("th", null, "Dataset"), el("th", null, "Kind"), el("th", null, "Result"));
  t.append(hr);
  const order = { fail: 0, busy: 1, skip: 2, ok: 3 };
  const rows = DATA.datasets
    .map((d) => ({ d, h: health.get(d.id) || { state: "busy", detail: "" } }))
    .sort((a, b) => (order[a.h.state] - order[b.h.state]) || a.d.id.localeCompare(b.d.id));

  for (const { d, h } of rows) {
    const tr = el("tr", h.state === "fail" ? "bad" : h.state === "ok" ? "good" : "");
    const idCell = el("td", "id");
    const link = el("button", null, d.id);
    link.type = "button";
    link.addEventListener("click", () => select(d.id));
    idCell.append(link);
    tr.append(idCell,
              el("td", null, d.rasterOnly ? "raster" : isQueryable(d) ? "features" : "reference"),
              el("td", "result", h.detail));
    t.append(tr);
  }
  wrap.append(t);
  r.append(wrap);
  r.scrollTop = at;
}

/* ------------------------------------------------------------------- boot */

async function boot() {
  DATA = await (await fetch("catalogue.json")).json();

  const chips = $("#chips");
  for (const f of FILTERS) {
    const c = el("button", "chip", f.label);
    c.type = "button";
    c.setAttribute("aria-pressed", "false");
    c.addEventListener("click", () => {
      active.has(f.key) ? active.delete(f.key) : active.add(f.key);
      c.setAttribute("aria-pressed", active.has(f.key));
      renderList();
    });
    chips.append(c);
  }
  $("#search").addEventListener("input", renderList);
  $("#check-all").addEventListener("click", checkAll);
  $("#monitor").addEventListener("click", () => {
    MonitorView.render($("#record"), DATA.datasets);
  });
  // Redraw the monitor as samples land, but only while it is the visible view.
  document.addEventListener("monitor:sample", () => {
    if ($("#record").querySelector(".mon-tiles")) {
      MonitorView.render($("#record"), DATA.datasets);
    }
  });

  renderList();
  const wanted = location.hash.slice(1);
  select(DATA.datasets.some((d) => d.id === wanted) ? wanted : "tsunami-evacuation-zones");
  loadGauges();
}

window.addEventListener("hashchange", () => {
  const id = location.hash.slice(1);
  if (id && id !== current?.id && DATA.datasets.some((d) => d.id === id)) select(id);
});

boot();
