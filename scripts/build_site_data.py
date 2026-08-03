#!/usr/bin/env python3
"""Flatten the catalogue, probe results, samples and research notes into one
JSON file for the static site. No other build step - the site is plain files.

Usage: python3 build_site_data.py
"""

import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
SITE = HERE / "site"
SAMPLES = HERE / "data" / "samples"


def load(name):
    return json.loads((HERE / name).read_text())


# Some hosts (NIWA) 403 a default python user-agent; a browser string is fine.
UA = {"User-Agent": "Mozilla/5.0 (compatible; wcc-gis-catalogue/1.0)"}


def service_layers(root):
    """Every layer a service publishes, with its real type.

    A layer advertising Query is not necessarily feature-queryable: the climate,
    slope and sea-level-rise layers are Raster Layers, and a /query against them
    returns 'Invalid or missing input parameters'. Only Feature Layers can run
    the query the page offers, so record the type and let the page adapt.
    """
    try:
        req = urllib.request.Request(root + "/layers?f=json", headers=UA)
        with urllib.request.urlopen(req, timeout=45) as r:
            payload = json.load(r)
    except Exception:
        return {}
    out = {}
    for lyr in (payload.get("layers") or []):
        out[lyr.get("id")] = {
            "name": lyr.get("name"),
            "type": lyr.get("type"),
            "geometryType": lyr.get("geometryType"),
            "fields": [{"name": f.get("name"),
                        "type": (f.get("type") or "").replace("esriFieldType", "")}
                       for f in (lyr.get("fields") or [])],
        }
    return out


def main():
    catalogue = load("catalogue.json")
    probes = {r["id"]: r for r in load("data/probe-results.json")["results"]}
    supp = load("data/sources-supplementary.json")
    resolved = supp["resolved"]

    # One request per distinct service tells us the type of every layer in it.
    roots = set()
    for record in catalogue["datasets"]:
        fix_u = (resolved.get(record["id"]) or {}).get("endpoint")
        u = fix_u or (record["url"] if record.get("link_type") == "arcgis_rest" else None)
        if u and "rest/services" in u:
            u = u.rstrip("/")
            if u.split("/")[-1].isdigit():
                u = u.rsplit("/", 1)[0]
            roots.add(u)
    roots.add("https://services3.arcgis.com/fp1tibNcN9mbExhG/arcgis/rest/services/"
              "CoastalFloodLayersARI100/FeatureServer")
    print(f"reading layer types from {len(roots)} services…")
    with ThreadPoolExecutor(max_workers=8) as pool:
        LAYERS = dict(zip(roots, pool.map(service_layers, roots)))

    out = []
    for record in catalogue["datasets"]:
        ident = record["id"]
        probe = probes.get(ident, {})
        fix = resolved.get(ident) or {}

        sample = SAMPLES / f"{ident}.json"
        meta = json.loads(sample.read_text()) if sample.exists() else {}

        # Where a live query should actually go: the spreadsheet's URL, or the
        # endpoint we had to go and find when the spreadsheet linked a web page.
        endpoint, layer = None, None
        if fix.get("endpoint") and "rest/services" in fix["endpoint"]:
            endpoint, layer = fix["endpoint"], fix.get("layer")
        elif record.get("link_type") == "arcgis_rest":
            endpoint, layer = record["url"], record.get("layer_id")

        # The service base, with any layer id stripped. A dataset may point at a
        # single layer, a group layer, or a whole service - all three are queryable
        # once you know which layer to hit, so let the page compose the URL.
        service_root, default_layer = None, None
        if endpoint:
            service_root = endpoint.rstrip("/")
            if service_root.split("/")[-1].isdigit():
                default_layer = int(service_root.split("/")[-1])
                service_root = service_root.rsplit("/", 1)[0]
            if layer is not None:
                default_layer = layer

        # Routes that are not an ArcGIS feature query — a WFS, a bulk CSV, an
        # API, vector tiles. Without these the page would call a dataset we DO
        # have data for "not a service".
        ACCESS = [
            ("wfs", "OGC WFS — GeoJSON, CQL_FILTER and bbox supported"),
            ("chemistry_csv", "Bulk CSV — measured values"),
            ("projection_table", "ArcGIS table — lookup by scenario"),
            ("sites_geojson", "Bulk GeoJSON — site locations"),
            ("vector_tiles", "Vector tiles — display only, no attributes"),
            ("token_gated_endpoint", "Exists but needs a token — not usable anonymously"),
            ("empty_service", "The service the source links to, which publishes nothing"),
        ]
        access = [{"kind": k, "label": label, "url": fix[k]}
                  for k, label in ACCESS if isinstance(fix.get(k), str)]
        if fix.get("auth"):
            access.append({"kind": "auth", "label": "Authentication", "url": fix["auth"]})

        children = [{"id": s.get("id"), "name": s.get("name")}
                    for s in (meta.get("subLayers") or meta.get("layers") or [])]

        is_group = meta.get("type") == "Group Layer"
        # A group layer's own id is not queryable; nor is a bare service root.
        if is_group or default_layer is None:
            default_layer = None if (is_group or len(children) != 1) else children[0]["id"]

        # Some services are published but publish nothing at all.
        empty_service = bool(service_root) and not children and default_layer is None

        known = LAYERS.get(service_root, {})
        for c in children:
            info = known.get(c["id"]) or {}
            c["type"] = info.get("type")
            c["queryable"] = info.get("type") == "Feature Layer"
        chosen_info = known.get(default_layer) or {}
        layer_type = chosen_info.get("type")

        # A service often nests its rasters under a Group Layer at id 0. Group
        # layers are never queryable themselves, so judge the service — and pick
        # the default child — from the real leaf layers only.
        leaves = [c for c in children if c["type"] != "Group Layer"]
        default_child = leaves[0]["id"] if leaves else None

        feature_queryable = (layer_type == "Feature Layer") if layer_type else None
        if default_layer is None and leaves:
            feature_queryable = any(c["queryable"] for c in leaves)
        raster_only = (
            layer_type == "Raster Layer" or
            (default_layer is None and bool(leaves) and
             all(c["type"] == "Raster Layer" for c in leaves)))

        out.append({
            "id": ident,
            "title": record.get("display_name") or record["name"],
            "sheetName": record["name"],
            "nameNote": record.get("name_note"),
            "description": record.get("description"),
            "scope": record["scope"],
            "authority": record["authority"],
            "theme": record.get("theme"),
            "themeLabel": record.get("theme_label"),
            "preparedBy": record.get("prepared_by"),
            "preparedFor": record.get("prepared_for"),
            "year": record.get("year"),
            "coverage": record.get("coverage"),
            "sourceRow": record["source_row"],
            "sheetUrl": record.get("url"),
            "linkType": record.get("link_type"),
            "serviceRoot": service_root,
            "defaultLayer": default_layer,
            "needsLayerChoice": bool(service_root) and default_layer is None and bool(children),
            "emptyService": empty_service,
            "defaultChild": default_child,
            "layerType": layer_type,
            "featureQueryable": feature_queryable,
            "rasterOnly": raster_only,
            "exportUrl": (service_root + "/export") if raster_only else None,
            "queryUrl": (f"{service_root}/{default_layer}/query"
                         if service_root and default_layer is not None else None),
            "isGroup": is_group,
            "children": children,
            "geometryType": (
                (known.get(default_layer if default_layer is not None else default_child)
                 or {}).get("geometryType") or probe.get("geometry_type")),
            "wkid": probe.get("wkid"),
            "maxRecordCount": probe.get("max_record_count"),
            # Prefer the resolved layer's own fields. The saved sample is the
            # parent (often a group layer or service root) and has none, which
            # is why the field list used to be empty for most datasets.
            "fields": (
                (known.get(default_layer if default_layer is not None else default_child)
                 or {}).get("fields")
                or [{"name": f.get("name"),
                     "type": (f.get("type") or "").replace("esriFieldType", "")}
                    for f in (meta.get("fields") or [])]),
            "status": probe.get("status"),
            "verification": probe.get("verification"),
            "note": fix.get("note"),
            "access": access,
            # "extra.niwa_coastal_flood" is published on the site under its own id.
            "useInstead": {"extra.niwa_coastal_flood": "coastal-flood-1pct-aep"}.get(
                fix.get("use_instead"), fix.get("use_instead")),
            "licence": fix.get("licence"),
            "bulkDownload": fix.get("bulk_download"),
            "duplicateOf": fix.get("duplicate_of"),
            "alternative": fix.get("alternative_catalogue_id"),
        })

    # Two live sources that are not spreadsheet rows but matter more than most of
    # what is: browsable alongside the catalogue rather than buried in a notes file.
    flood = supp["extra"]["niwa_coastal_flood"]
    out.append({
        "id": "coastal-flood-1pct-aep", "title": flood["name"],
        "sheetName": None, "nameNote": None, "description": flood["why"],
        "scope": "national", "authority": "NIWA", "theme": "coastal_inundation",
        "themeLabel": "Coastal Inundation", "preparedBy": "NIWA", "preparedFor": None,
        "year": "2023", "coverage": "National", "sourceRow": None,
        "sheetUrl": flood["endpoint"], "linkType": "arcgis_rest",
        "serviceRoot": flood["endpoint"].rsplit("/", 1)[0],
        "defaultLayer": int(flood["endpoint"].rsplit("/", 1)[1]),
        "needsLayerChoice": False, "emptyService": False, "access": [],
        "useInstead": None, "licence": flood.get("licence"),
        "defaultChild": None, "layerType": "Feature Layer", "featureQueryable": True,
        "rasterOnly": False, "exportUrl": None,
        "queryUrl": flood["endpoint"] + "/query", "isGroup": False, "children": [],
        "geometryType": "esriGeometryPolygon", "wkid": 2193, "maxRecordCount": 2000,
        "fields": [{"name": k, "type": ""} for k in flood["fields"]],
        "status": "ok", "verification": "metadata_confirmed",
        "note": "Not in the WCC spreadsheet. " + flood["gotcha"],
        "bulkDownload": None, "duplicateOf": None, "alternative": None,
    })

    SITE.mkdir(exist_ok=True)
    payload = {
        "generated": load("data/probe-results.json")["probed_at"],
        "counts": catalogue["counts"],
        "hilltop": supp["extra"]["gw_hilltop"],
        "datasets": out,
    }
    (SITE / "catalogue.json").write_text(json.dumps(payload, ensure_ascii=False) + "\n")

    # Write the resolved layer facts back into catalogue.json so wcc_gis can
    # answer "is this queryable?" offline and correctly. Deriving it from the
    # spreadsheet's link_type both hid the datasets the endpoint research
    # rescued and counted rasters as queryable.
    enrichment = {d["id"]: d for d in out}
    for record in catalogue["datasets"]:
        e = enrichment.get(record["id"])
        if not e:
            continue
        record["service_root"] = e["serviceRoot"]
        record["resolved_layer"] = e["defaultLayer"]
        record["default_child"] = e["defaultChild"]
        record["layer_type"] = e["layerType"]
        record["feature_queryable"] = bool(e["featureQueryable"]) and not e["rasterOnly"]
        record["raster_only"] = bool(e["rasterOnly"])
        record["empty_service"] = bool(e["emptyService"])
    (HERE / "catalogue.json").write_text(
        json.dumps(catalogue, indent=2, ensure_ascii=False) + "\n")
    print(f"catalogue.json: merged resolved layer facts into "
          f"{sum(1 for r in catalogue['datasets'] if r.get('service_root'))} records")

    feat = sum(1 for d in out if d["featureQueryable"])
    rast = sum(1 for d in out if d["rasterOnly"])
    print(f"site/catalogue.json: {len(out)} datasets — "
          f"{feat} feature-queryable, {rast} raster (image only)")


if __name__ == "__main__":
    main()
