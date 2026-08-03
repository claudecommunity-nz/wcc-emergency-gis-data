"""wcc_gis - a tiny client for the Wellington emergency-management GIS catalogue.

Single file, standard library only. Copy it into your project and go.

    import wcc_gis

    wcc_gis.search("tsunami")                          # find a dataset
    wcc_gis.info("footpaths")                          # what is it, what fields
    wcc_gis.features("tsunami-evacuation-zones", limit=5)   # rows, already in WGS84
    wcc_gis.geojson("footpaths", bbox=WELLINGTON)      # GeoJSON for a map

Datasets are addressed by a short readable id: "footpaths",
"earthquake-prone-buildings", "tsunami-evacuation-zones". `wcc_gis.ids()` lists
them all; `wcc_gis.search()` finds them.

Everything that returns geometry returns **WGS84 lon/lat**. The councils publish
in NZTM2000 (EPSG:2193); asking for anything else silently gives you coordinates
in metres that will not plot on a web map. This module always sends outSR=4326.

Live river level and rainfall come from a different system (Hilltop XML):

    wcc_gis.hilltop_sites()                      # 2787 gauges with lat/lng
    wcc_gis.hilltop_data("Hutt River at Taita Gorge", "Stage")
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Iterable

__all__ = [
    "WELLINGTON", "HILLTOP", "GisError",
    "catalogue", "datasets", "get", "name", "ids", "search", "info", "sublayers",
    "query", "geojson", "features", "count", "fields",
    "hilltop_sites", "hilltop_measurements", "hilltop_data", "hilltop_units",
]

HERE = Path(__file__).resolve().parent


def _find(*names):
    """Look beside this file, then in ./data, then in the working directory.

    Keeps the module copy-pasteable: drop wcc_gis.py and catalogue.json into a
    project together and it still works.
    """
    for base in (HERE, HERE / "data", Path.cwd(), Path.cwd() / "data"):
        for name in names:
            candidate = base / name
            if candidate.exists():
                return candidate
    return HERE / names[0]


CATALOGUE_PATH = _find("catalogue.json", "wcc-em-gis-datasets.json")
SUPPLEMENTARY_PATH = _find("sources-supplementary.json")

#: Bounding box for Wellington City, as (west, south, east, north) in WGS84.
WELLINGTON = (174.62, -41.36, 174.94, -41.14)

#: Greater Wellington's live telemetry server (river level, flow, rainfall).
HILLTOP = "https://hilltop.gw.govt.nz/Telemetry.hts"

TIMEOUT = 30
USER_AGENT = "wcc_gis/1.0 (Wellington emergency hackathon)"


class GisError(RuntimeError):
    """Raised with a readable message when a request or lookup fails."""


# --------------------------------------------------------------------------
# catalogue
# --------------------------------------------------------------------------

_cache: dict[str, Any] = {}


def catalogue() -> dict:
    """The whole catalogue as a dict, loaded once."""
    if "catalogue" not in _cache:
        if not CATALOGUE_PATH.exists():
            raise GisError(
                f"catalogue.json not found (looked beside {HERE} and in ./data). "
                f"Keep it next to wcc_gis.py, or run "
                f"scripts/build_dataset_catalogue.py to regenerate it.")
        _cache["catalogue"] = json.loads(CATALOGUE_PATH.read_text())
        supp = (json.loads(SUPPLEMENTARY_PATH.read_text())
                if SUPPLEMENTARY_PATH.exists() else {"resolved": {}})
        _cache["resolved"] = supp.get("resolved", {})
    return _cache["catalogue"]


def datasets() -> list[dict]:
    """Every dataset record."""
    return catalogue()["datasets"]


def name(dataset: str) -> str:
    """The readable display name, e.g. 'Tsunami Evacuation Zones (Wellington City)'."""
    record = get(dataset)
    return record.get("display_name") or record["name"]


def ids(**filters) -> list[str]:
    """Every dataset id, optionally filtered as in :func:`search`."""
    return [r["id"] for r in search(**filters)]


def get(dataset: str) -> dict:
    """One dataset by id, e.g. ``get("footpaths")``."""
    for record in datasets():
        if record["id"] == dataset:
            return record
    near = [r["id"] for r in datasets() if dataset.lower() in r["id"]][:5]
    raise GisError(f"No dataset {dataset!r}."
                   + (f" Did you mean: {', '.join(near)}?" if near else
                      " Try wcc_gis.search(...) or see docs/README.md."))


def search(text: str = "", *, scope: str | None = None,
           theme: str | None = None, queryable: bool | None = None) -> list[dict]:
    """Find datasets by free text, scope ('wcc'/'regional'/'national'), or theme.

    ``queryable=True`` restricts to ArcGIS REST layers you can actually query.
    """
    needle = text.lower()
    out = []
    for record in datasets():
        haystack = " ".join(str(record.get(k) or "") for k in
                            ("display_name", "name", "id", "description",
                             "theme", "prepared_by")).lower()
        if needle and needle not in haystack:
            continue
        if scope and record["scope"] != scope:
            continue
        if theme and record.get("theme") != theme:
            continue
        if queryable is not None and _is_queryable(record) != queryable:
            continue
        out.append(record)
    return out


def _is_queryable(record: dict) -> bool:
    return record.get("link_type") == "arcgis_rest"


def _layer_url(dataset_id: str, layer: int | None = None) -> str:
    """Resolve a dataset id to a queryable ArcGIS layer URL.

    Falls back to the hand-researched endpoint in sources-supplementary.json
    when the spreadsheet linked an HTML page instead of a service. ``layer``
    overrides the layer id, which is how you reach a group layer's children.
    """
    record = get(dataset_id)
    catalogue()  # ensure _cache["resolved"] is populated
    resolved = _cache["resolved"].get(dataset_id) or {}

    # A researched endpoint exists because the spreadsheet's link is wrong or
    # broken, so it takes precedence over the sheet's own URL.
    if resolved.get("endpoint") and "rest/services" in resolved["endpoint"]:
        url, default_layer = resolved["endpoint"], resolved.get("layer")
    elif _is_queryable(record):
        url, default_layer = record["url"], record.get("layer_id")
    else:
        hint = resolved.get("note") or "It is a web page, not a queryable service."
        raise GisError(f"{dataset_id} is not queryable. {hint}")

    # An explicit layer= always wins: it is how callers reach a group layer's
    # children, so it must override the layer baked into the catalogue URL.
    url = url.rstrip("/")
    chosen = layer if layer is not None else default_layer
    if chosen is not None:
        if url.split("/")[-1].isdigit():
            url = url.rsplit("/", 1)[0]
        url = f"{url}/{chosen}"
    if not url.split("/")[-1].isdigit():
        # A service publishing exactly one queryable layer has no ambiguity —
        # use it rather than making every caller pass layer=0.
        only = _sole_layer(url)
        if only is not None:
            return f"{url}/{only}"
        raise GisError(
            f"{dataset_id} points at a whole service, not a single layer.\n"
            f"  Pick one with layer=:\n{_service_layers(url)}")
    return url


def _sole_layer(service_url: str) -> int | None:
    """The id of the only real layer in a service, or None if it is ambiguous."""
    try:
        payload = _fetch_json(service_url, {"f": "json"})
    except GisError:
        return None
    leaves = [lyr for lyr in (payload.get("layers") or [])
              if lyr.get("type") != "Group Layer"]
    return leaves[0].get("id") if len(leaves) == 1 else None


def _service_layers(service_url: str) -> str:
    """List a service's layers, for the 'which layer?' error message."""
    try:
        payload = _fetch_json(service_url, {"f": "json"})
    except GisError:
        return f"    (could not list layers - browse {service_url}?f=json)"
    layers = payload.get("layers") or []
    if not layers:
        return f"    (service publishes no layers - browse {service_url}?f=json)"
    return "\n".join(f"    layer={lyr.get('id'):<4} {lyr.get('name')}"
                     for lyr in layers[:25])


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------

def _fetch(url: str, params: dict | None = None) -> bytes:
    if params:
        url = f"{url}?{urllib.parse.urlencode(params)}"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            return response.read()
    except Exception as exc:  # noqa: BLE001 - surfaced with context below
        raise GisError(f"Request failed: {url}\n  {exc}") from exc


def _fetch_json(url: str, params: dict | None = None) -> dict:
    body = _fetch(url, params)
    try:
        payload = json.loads(body)
    except json.JSONDecodeError as exc:
        raise GisError(f"Expected JSON from {url}, got {body[:80]!r}") from exc
    # ArcGIS reports failures as HTTP 200 with an error object in the body.
    if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
        err = payload["error"]
        raise GisError(f"ArcGIS error {err.get('code')}: {err.get('message')} "
                       f"({url})")
    return payload


# --------------------------------------------------------------------------
# querying layers
# --------------------------------------------------------------------------

def info(dataset_id: str, layer: int | None = None) -> dict:
    """Layer metadata: geometry type, field list, record limit, child layers.

    A ``type`` of ``"Group Layer"`` means you cannot query this id directly -
    pick one of ``sublayers`` and pass it as ``layer=``.
    """
    payload = _fetch_json(_layer_url(dataset_id, layer), {"f": "json"})
    return {
        "id": dataset_id,
        "layer": layer,
        "name": payload.get("name"),
        "type": payload.get("type"),
        "geometry_type": payload.get("geometryType"),
        "description": (payload.get("description") or "").strip() or None,
        "max_record_count": payload.get("maxRecordCount"),
        "sublayers": [{"id": s.get("id"), "name": s.get("name")}
                      for s in payload.get("subLayers") or []],
        "fields": [{"name": f.get("name"), "type": f.get("type"),
                    "alias": f.get("alias")}
                   for f in payload.get("fields") or []],
    }


def sublayers(dataset_id: str) -> list[dict]:
    """Child layers of a group layer - ``[]`` when the layer is directly queryable.

    Roughly 23 of the catalogue's ArcGIS entries are group layers: the PDP
    tsunami and fault overlays, and every regional climate variable (each is a
    group of eight projection layers).
    """
    return info(dataset_id)["sublayers"]


def _check_queryable(dataset_id: str, layer: int | None) -> None:
    """Turn ArcGIS's opaque 'Invalid or missing input parameters' into advice."""
    meta = info(dataset_id, layer)

    # A raster layer is a grid of values, not features. It advertises a Query
    # capability but a feature query against it just fails.
    if meta["type"] == "Raster Layer":
        root = _layer_url(dataset_id, layer).rsplit("/", 1)[0]
        chosen = layer if layer is not None else get(dataset_id).get("layer_id", 0)
        raise GisError(
            f"{dataset_id} layer {chosen} is a raster layer, not features - there is "
            f"nothing to list. Ask the service to draw it instead:\n"
            f"  {root}/export?bbox=174.62,-41.36,174.94,-41.14&bboxSR=4326"
            f"&layers=show:{chosen}&format=png32&f=image")

    if layer is not None:
        return
    if meta["type"] == "Group Layer":
        children = ", ".join(f"{s['id']} ({s['name']})" for s in meta["sublayers"])
        raise GisError(
            f"{dataset_id} ({meta['name']!r}) is a group layer and cannot be "
            f"queried directly. Pass one of its children as layer=:\n  {children}\n"
            f"e.g. wcc_gis.features({dataset_id!r}, layer={meta['sublayers'][0]['id']})"
            if meta["sublayers"] else
            f"{dataset_id} is a group layer with no children published.")


def fields(dataset_id: str, layer: int | None = None) -> list[str]:
    """Just the field names, for building a ``where`` clause or ``out_fields``."""
    return [f["name"] for f in info(dataset_id, layer)["fields"]]


def count(dataset_id: str, where: str = "1=1", layer: int | None = None) -> int:
    """How many features match - cheap, ask this before pulling everything."""
    _check_queryable(dataset_id, layer)
    payload = _fetch_json(_layer_url(dataset_id, layer) + "/query",
                          {"where": where, "returnCountOnly": "true", "f": "json"})
    return payload.get("count", 0)


def query(dataset_id: str, *, where: str = "1=1", out_fields: str | Iterable[str] = "*",
          bbox: tuple[float, float, float, float] | None = None,
          limit: int | None = None, offset: int = 0, layer: int | None = None,
          geometry: bool = True, extra: dict | None = None) -> dict:
    """Raw ArcGIS query, always returning GeoJSON in WGS84.

    ``bbox`` is (west, south, east, north) in WGS84 - use ``WELLINGTON`` for the city.
    ``limit`` caps records; the server also enforces its own maxRecordCount.
    ``layer`` selects a child of a group layer (see :func:`sublayers`).
    """
    _check_queryable(dataset_id, layer)
    if not isinstance(out_fields, str):
        out_fields = ",".join(out_fields)

    params: dict[str, Any] = {
        "where": where,
        "outFields": out_fields,
        "outSR": 4326,              # never drop this - the source is NZTM (2193)
        "returnGeometry": str(bool(geometry)).lower(),
        "f": "geojson",
    }
    if bbox:
        west, south, east, north = bbox
        params.update({
            "geometry": f"{west},{south},{east},{north}",
            "geometryType": "esriGeometryEnvelope",
            "inSR": 4326,
            "spatialRel": "esriSpatialRelIntersects",
        })
    if limit:
        params["resultRecordCount"] = limit
    if offset:
        params["resultOffset"] = offset
    if extra:
        params.update(extra)

    return _fetch_json(_layer_url(dataset_id, layer) + "/query", params)


def geojson(dataset_id: str, **kwargs) -> dict:
    """A GeoJSON FeatureCollection, ready for MapLibre/Leaflet."""
    return query(dataset_id, **kwargs)


def features(dataset_id: str, **kwargs) -> list[dict]:
    """Flat rows: every attribute plus ``lat``/``lng`` of the geometry's first point.

    Convenient when you want to publish one record per feature and just need
    somewhere to put the pin. For real geometry use :func:`geojson`.
    """
    collection = query(dataset_id, **kwargs)
    rows = []
    for feature in collection.get("features") or []:
        row = dict(feature.get("properties") or {})
        point = _first_point(feature.get("geometry"))
        row["lng"], row["lat"] = point if point else (None, None)
        rows.append(row)
    return rows


def _first_point(geometry: dict | None) -> tuple[float, float] | None:
    if not geometry:
        return None
    coords = geometry.get("coordinates")
    while isinstance(coords, list) and coords and isinstance(coords[0], list):
        coords = coords[0]
    if isinstance(coords, list) and len(coords) >= 2:
        return float(coords[0]), float(coords[1])
    return None


# --------------------------------------------------------------------------
# Hilltop - live river level, flow and rainfall
# --------------------------------------------------------------------------

def _hilltop(**params) -> ET.Element:
    # Hilltop needs %20 for spaces; a '+' is not decoded and returns "No data".
    query_string = "&".join(
        f"{k}={urllib.parse.quote(str(v), safe='')}" for k, v in params.items())
    body = _fetch(f"{HILLTOP}?{query_string}")
    try:
        root = ET.fromstring(body)
    except ET.ParseError as exc:
        # Some sites answer with an HTML error page or an empty body. Surface it
        # as a GisError so callers can catch one exception type, not two.
        raise GisError(
            f"Hilltop did not return XML for {params.get('Site', '?')!r} "
            f"({params.get('Measurement', '')}): {body[:60]!r}") from exc
    error = root.findtext("Error")
    if error:
        raise GisError(f"Hilltop: {error}")
    return root


def hilltop_sites(with_coordinates: bool = True) -> list[dict]:
    """Every telemetry gauge. Coordinates are already WGS84."""
    root = _hilltop(service="Hilltop", request="SiteList", location="LatLong")
    sites = []
    for site in root.findall("Site"):
        lat, lng = site.findtext("Latitude"), site.findtext("Longitude")
        if with_coordinates and not (lat and lng):
            continue
        sites.append({"site": site.get("Name"),
                      "lat": float(lat) if lat else None,
                      "lng": float(lng) if lng else None})
    return sites


def hilltop_measurements(site: str) -> list[str]:
    """What this gauge records, e.g. 'Stage', 'Flow', 'Rainfall'."""
    root = _hilltop(service="Hilltop", request="MeasurementList", Site=site)
    return [m.get("Name") for m in root.iter("Measurement") if m.get("Name")]


def hilltop_units(site: str, measurement: str = "Stage") -> str | None:
    """The units this gauge reports for a measurement, e.g. 'm³/sec' or 'mm'.

    Worth calling once before you label a chart: flow is cubic metres per
    second, stage is millimetres, rainfall is millimetres.
    """
    root = _hilltop(service="Hilltop", request="GetData", Site=site,
                    Measurement=measurement, TimeInterval="PT1H")
    node = root.find(".//Units")
    return node.text if node is not None else None


def hilltop_data(site: str, measurement: str = "Stage",
                 interval: str = "PT6H") -> list[dict]:
    """Observations for a gauge. ``interval`` is ISO 8601: PT6H, P1D, P7D.

    Returns ``[{"time": "2026-08-03T20:40:00", "value": 24613.0}, ...]``
    oldest first.

    Units vary by measurement and are NOT what you might assume - flow is
    m³/sec, stage is mm. Ask :func:`hilltop_units` rather than guessing.
    """
    root = _hilltop(service="Hilltop", request="GetData", Site=site,
                    Measurement=measurement, TimeInterval=interval)
    readings = []
    for entry in root.iter("E"):
        time, value = entry.findtext("T"), entry.findtext("I1")
        if time and value is not None:
            try:
                readings.append({"time": time, "value": float(value)})
            except ValueError:
                readings.append({"time": time, "value": value})
    return readings


if __name__ == "__main__":
    cat = catalogue()
    print(f"{cat['counts']['total']} datasets "
          f"({len(search(queryable=True))} queryable ArcGIS layers)")
    print(f"live gauges: {len(hilltop_sites())}")
    print("\ntry:  python3 -c \"import wcc_gis; "
          "print(wcc_gis.features('tsunami-evacuation-zones', limit=3))\"")
