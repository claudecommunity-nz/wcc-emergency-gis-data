#!/usr/bin/env python3
"""Write one markdown page per dataset into docs/, plus an index.

Everything here comes from files already on disk - the catalogue, the probe
results, and the saved sample responses - except the live feature counts, which
are fetched in parallel (a returnCountOnly query is cheap). Nothing is invented:
where a fact is unknown the page says so.

Usage: python3 generate_endpoint_docs.py [--no-counts]
"""

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import wcc_gis

HERE = Path(__file__).resolve().parent.parent
DOCS = HERE / "docs"
SAMPLES = HERE / "data" / "samples"

# ArcGIS query parameters worth knowing about, with what they do here.
QUERY_PARAMS = [
    ("where", "SQL filter on attributes, e.g. `Zone_Class = 1`. Default `1=1` (everything).", "`1=1`"),
    ("outFields", "Comma-separated field names, or `*` for all.", "`*`"),
    ("outSR", "**Output spatial reference. Always send `4326`** or you get NZTM metres.", "layer's own (2193)"),
    ("f", "Response format: `geojson`, `json`, `html`, `pjson`.", "`html`"),
    ("geometry", "Spatial filter, e.g. `west,south,east,north` with an envelope.", "none"),
    ("geometryType", "Shape of `geometry`, usually `esriGeometryEnvelope`.", "none"),
    ("inSR", "Spatial reference of your `geometry` - send `4326` if you pass WGS84.", "layer's own"),
    ("spatialRel", "How to compare, usually `esriSpatialRelIntersects`.", "`esriSpatialRelIntersects`"),
    ("resultRecordCount", "Page size. Capped by the layer's `maxRecordCount`.", "layer maximum"),
    ("resultOffset", "Skip this many records - use with `resultRecordCount` to page.", "`0`"),
    ("returnCountOnly", "`true` returns just `{\"count\": N}` - cheap, ask before pulling.", "`false`"),
    ("returnGeometry", "`false` drops geometry when you only need attributes.", "`true`"),
    ("orderByFields", "Sort, e.g. `OBJECTID DESC`.", "unordered"),
]


def load(path):
    return json.loads(path.read_text())


def sample_for(dataset_id):
    for suffix in (".json", ".html"):
        candidate = SAMPLES / f"{dataset_id}{suffix}"
        if candidate.exists():
            return candidate
    return None


def field_table(fields):
    if not fields:
        return "_No field list published (group layers and raster services have none)._"
    rows = ["| Field | Type |", "|---|---|"]
    for field in fields[:60]:
        kind = (field.get("type") or "").replace("esriFieldType", "")
        rows.append(f"| `{field.get('name')}` | {kind} |")
    if len(fields) > 60:
        rows.append(f"| _… {len(fields) - 60} more_ | |")
    return "\n".join(rows)


def example_payload(dataset_id, probe):
    """A trimmed, real excerpt of what this endpoint returned."""
    path = sample_for(dataset_id)
    if not path or path.suffix != ".json":
        return None
    payload = load(path)
    keep = {}
    for key in ("id", "name", "type", "geometryType", "description",
                "maxRecordCount", "currentVersion", "copyrightText"):
        if payload.get(key) not in (None, ""):
            keep[key] = payload[key]
    if isinstance(payload.get("description"), str) and len(keep.get("description", "")) > 300:
        keep["description"] = keep["description"][:300] + " …"
    if payload.get("extent"):
        keep["extent"] = payload["extent"]
    if payload.get("subLayers"):
        keep["subLayers"] = [{"id": s.get("id"), "name": s.get("name")}
                             for s in payload["subLayers"]]
    if payload.get("layers"):
        keep["layers"] = [{"id": s.get("id"), "name": s.get("name")}
                          for s in payload["layers"][:12]]
    if payload.get("fields"):
        keep["fields"] = [{"name": f.get("name"), "type": f.get("type")}
                          for f in payload["fields"][:6]]
        if len(payload["fields"]) > 6:
            keep["fields"].append("… %d more" % (len(payload["fields"]) - 6))
    return json.dumps(keep, indent=2)[:2600]


def page(record, probe, resolved, count, extra=None):
    extra = extra or {}
    ident = record["id"]
    display = record.get("display_name") or record["name"]
    lines = [f"# {ident} — {display}", ""]

    if display != record["name"]:
        lines += [f"_The spreadsheet calls this **{record['name']}**."
                  + (f" {record['name_note']}_" if record.get("name_note") else "_"), ""]
    if record.get("description"):
        lines += [record["description"], ""]

    # --- provenance -------------------------------------------------------
    lines += ["## Provenance", "",
              "| | |", "|---|---|",
              f"| Scope | {record['scope']} ({record['authority']}) |",
              f"| Theme | {record.get('theme_label') or '—'} |",
              f"| Prepared for | {record.get('prepared_for') or '—'} |",
              f"| Prepared by | {record.get('prepared_by') or '—'} |",
              f"| Year | {record.get('year') or '—'} |",
              f"| Coverage | {record.get('coverage') or '—'} |",
              f"| Source row | `{record['source_row']}` of the WCC spreadsheet |"]
    if record.get("inherited_fields"):
        lines.append(f"| Inherited | {', '.join(record['inherited_fields'])} "
                     f"(blank in the sheet, taken from a sibling layer) |")
    lines.append("")

    status = probe.get("status")
    verification = probe.get("verification")

    # --- access -----------------------------------------------------------
    lines += ["## Endpoint", ""]
    if record.get("url"):
        lines += [f"```\n{record['url']}\n```", ""]
    else:
        lines += ["_The spreadsheet has no link for this dataset._", ""]

    if resolved:
        lines += ["> **Note from checking this link.** " + resolved["note"], ""]
        if resolved.get("endpoint"):
            lines += [f"> Use instead:\n> ```\n> {resolved['endpoint']}\n> ```", ""]
        if resolved.get("alternative_catalogue_id"):
            lines += [f"> See [{resolved['alternative_catalogue_id']}]"
                      f"({resolved['alternative_catalogue_id']}.md) instead.", ""]

    badge = {"ok": "live", "item_not_public": "**not public**",
             "item_unresolved": "**dead link**", "no_url": "**no link**"}.get(status, status)
    lines += [f"- Status when probed: {badge}",
              f"- Kind: `{record.get('link_type') or 'none'}`"]
    if verification == "reachable_only":
        lines.append("- Verification: page loads, but that does not prove the data "
                     "is still published there")
    elif verification == "metadata_confirmed":
        lines.append("- Verification: returned real layer metadata")
    if probe.get("wkid"):
        lines.append(f"- Native projection: EPSG:{probe['wkid']} "
                     f"{'(NZTM2000 — request `outSR=4326`)' if probe['wkid'] == 2193 else ''}")
    if probe.get("geometry_type"):
        lines.append(f"- Geometry: `{probe['geometry_type']}`")
    if probe.get("max_record_count"):
        lines.append(f"- Max records per request: `{probe['max_record_count']}`")
    if extra.get("layerType"):
        lines.append(f"- Layer type: `{extra['layerType']}`")
    if extra.get("rasterOnly"):
        lines.append("- **Raster layer — there are no features to query.** Ask the "
                     "service to draw it instead (see below).")
    if count is not None:
        lines.append(f"- Features: `{count}`")
    lines.append("")

    if extra.get("rasterOnly") and extra.get("serviceRoot"):
        layer = extra.get("defaultLayer")
        if layer is None:
            layer = extra.get("defaultChild")
        lines += ["```",
                  f"{extra['serviceRoot']}/export?bbox=174.62,-41.36,174.94,-41.14"
                  f"&bboxSR=4326&imageSR=4326&size=760,470&layers=show:{layer}"
                  f"&format=png32&transparent=true&f=image",
                  "```", ""]

    if extra.get("access"):
        lines += ["### Other ways to get this data", "",
                  "| Route | What it gives you |", "|---|---|"]
        for a in extra["access"]:
            lines.append(f"| `{a['kind'].replace('_', ' ')}` | {a['label']}<br>`{a['url']}` |")
        lines.append("")
    if extra.get("useInstead"):
        lines += [f"> The data behind this row is published separately — see "
                  f"[{extra['useInstead']}]({extra['useInstead']}.md).", ""]

    # --- group layers -----------------------------------------------------
    sublayers = probe.get("layers") if probe.get("layer_count") else None
    if probe.get("layer_type") == "Group Layer" or sublayers:
        children = json.loads(sample_for(ident).read_text()).get("subLayers") or sublayers or []
        if children:
            lines += ["## Child layers", "",
                      "This id is a **group layer** (or whole service) and cannot be "
                      "queried directly — pick a child:", "",
                      "| layer= | Name |", "|---:|---|"]
            lines += [f"| `{c.get('id')}` | {c.get('name')} |" for c in children[:30]]
            lines.append("")

    # --- usage ------------------------------------------------------------
    if record.get("link_type") == "arcgis_rest" or (resolved or {}).get("endpoint"):
        lines += ["## Use it", "", "```python", "import wcc_gis", ""]
        if probe.get("layer_type") == "Group Layer":
            first = (json.loads(sample_for(ident).read_text()).get("subLayers") or [{}])[0]
            lines += [f"wcc_gis.sublayers({ident!r})            # list the children",
                      f"rows = wcc_gis.features({ident!r}, layer={first.get('id')}, limit=5)"]
        else:
            lines += [f"wcc_gis.info({ident!r})                 # fields, geometry, limits",
                      f"wcc_gis.count({ident!r})                # how many features",
                      f"rows = wcc_gis.features({ident!r}, limit=5)   # WGS84 lat/lng",
                      f"gj   = wcc_gis.geojson({ident!r}, bbox=wcc_gis.WELLINGTON)"]
        lines += ["```", ""]

        example = f"{record.get('url') or resolved.get('endpoint')}"
        if example and example.rstrip('/').split('/')[-1].isdigit():
            lines += ["Or straight HTTP:", "", "```",
                      f"{example}/query"
                      "?where=1%3D1&outFields=*&outSR=4326&resultRecordCount=5&f=geojson",
                      "```", ""]

        lines += ["### Supported query parameters", "",
                  "| Parameter | What it does | Default |", "|---|---|---|"]
        lines += [f"| `{n}` | {d} | {v} |" for n, d, v in QUERY_PARAMS]
        lines.append("")

    fields = extra.get("fields")
    if not fields and probe.get("field_count") and sample_for(ident):
        fields = [{"name": f.get("name"),
                   "type": (f.get("type") or "").replace("esriFieldType", "")}
                  for f in (json.loads(sample_for(ident).read_text()).get("fields") or [])]
    if fields:
        lines += [f"## Fields — {len(fields)}", "", field_table(fields), ""]

    payload = example_payload(ident, probe)
    if payload:
        lines += ["## Example response", "",
                  f"Trimmed from the saved sample "
                  f"([`data/samples/{ident}.json`](../data/samples/{ident}.json)):", "",
                  "```json", payload, "```", ""]
    elif sample_for(ident):
        lines += ["## Saved response", "",
                  f"This link returns HTML, saved at "
                  f"[`data/samples/{ident}.html`](../data/samples/{ident}.html)."]
        if probe.get("page_title"):
            lines.append(f" Page title: _{probe['page_title']}_")
        lines.append("")

    lines += ["---", "",
              "[← all datasets](README.md) · "
              "generated by `generate_endpoint_docs.py` — do not edit by hand"]
    return "\n".join(lines)


def index(records, probes, counts):
    lines = ["# Dataset endpoints", "",
             "**[Explore these interactively →](https://claudecommunity-nz.github.io/wcc-emergency-gis-data/)**", "",
             "One page per dataset. Ids are stable — use them with `wcc_gis`.", "",
             "```python", "import wcc_gis",
             "wcc_gis.search('flood')                 # find one",
             "wcc_gis.features('tsunami-evacuation-zones', limit=5)   # rows in WGS84", "```", "",
             "**[Live telemetry](live-telemetry.md)** — river level, flow and rainfall "
             "from Greater Wellington's Hilltop server. Not in the spreadsheet, and the "
             "only real-time regional feed here.", "",
             "**[Additional sources](additional-sources.md)** — 60+ verified feeds "
             "for the hackathon: emergency alerts, power and water outages, "
             "GeoNet's live tsunami gauges, transport status, population layers — "
             "plus the dead ends already ruled out.", ""]

    for scope, label in (("wcc", "Wellington City Council"),
                         ("regional", "Greater Wellington Regional Council"),
                         ("national", "National")):
        lines += [f"## {label}", "",
                  "| id | Dataset | Theme | Features | Status |", "|---|---|---|---:|---|"]
        for record in [r for r in records if r["scope"] == scope]:
            probe = probes.get(record["id"], {})
            count = counts.get(record["id"])
            status = {"ok": "live", "item_not_public": "not public",
                      "item_unresolved": "dead link",
                      "no_url": "no link"}.get(probe.get("status"), probe.get("status", ""))
            if probe.get("verification") == "reachable_only":
                status = "page only"
            lines.append(
                f"| [`{record['id']}`]({record['id']}.md) "
                f"| {record.get('display_name') or record['name']} "
                f"| {record.get('theme_label') or '—'} "
                f"| {count if count is not None else '—'} | {status} |")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-counts", action="store_true",
                        help="skip the live feature-count queries")
    args = parser.parse_args()

    catalogue = load(HERE / "catalogue.json")
    site_path = HERE / "site" / "catalogue.json"
    enriched = ({r["id"]: r for r in load(site_path)["datasets"]}
                if site_path.exists() else {})
    probes = {r["id"]: r for r in load(HERE / "data" / "probe-results.json")["results"]}
    resolutions = load(HERE / "data" / "sources-supplementary.json")["resolved"]
    records = catalogue["datasets"]

    # build_site_data.py adds sources that are not spreadsheet rows (the NIWA
    # coastal flood layer). They are real datasets, so they get pages too.
    known = {r["id"] for r in records}
    for extra_record in enriched.values():
        if extra_record["id"] in known:
            continue
        records.append({
            "id": extra_record["id"], "name": extra_record["title"],
            "display_name": extra_record["title"],
            "description": extra_record["description"],
            "scope": extra_record["scope"], "authority": extra_record["authority"],
            "theme": extra_record["theme"], "theme_label": extra_record["themeLabel"],
            "prepared_by": extra_record["preparedBy"],
            "prepared_for": extra_record["preparedFor"],
            "year": extra_record["year"], "coverage": extra_record["coverage"],
            "source_row": "n/a — not in the spreadsheet",
            "url": extra_record["sheetUrl"], "link_type": extra_record["linkType"],
            "link_label": None, "inherited_fields": [],
        })

    counts = {}
    if not args.no_counts:
        def safe_count(record):
            try:
                return record["id"], wcc_gis.count(record["id"])
            except Exception:
                return record["id"], None
        with ThreadPoolExecutor(max_workers=8) as pool:
            counts = {k: v for k, v in pool.map(safe_count, records) if v is not None}

    DOCS.mkdir(exist_ok=True)
    for record in records:
        text = page(record, probes.get(record["id"], {}),
                    resolutions.get(record["id"]), counts.get(record["id"]),
                    enriched.get(record["id"], {}))
        (DOCS / f"{record['id']}.md").write_text(text + "\n")
    (DOCS / "README.md").write_text(index(records, probes, counts) + "\n")

    print(f"wrote {len(records) + 1} pages to {DOCS.name}/ "
          f"({len(counts)} with live feature counts)")


if __name__ == "__main__":
    main()
