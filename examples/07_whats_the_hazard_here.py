#!/usr/bin/env python3
"""07 — Point-in-polygon: which hazards apply at a given location?

The SDK's `bbox` covers the common case. For anything else — a point, a polygon,
a buffer — pass ArcGIS parameters straight through with `extra=`. That escape
hatch is the whole reason the SDK stays small.

    python3 examples/07_whats_the_hazard_here.py
"""
import _bootstrap  # noqa: F401
import wcc_gis

PLACES = {
    "Wellington Railway Station": (-41.2790, 174.7804),
    "Island Bay":                 (-41.3391, 174.7714),
    "Karori":                     (-41.2847, 174.7456),
}

# Each entry: dataset, which field to report, and how to describe a hit.
HAZARDS = [
    ("tsunami-evacuation-zones", ["Zone_Class", "Location"], "tsunami evacuation zone"),
    ("liquefaction-regional",    ["*"],                      "liquefaction potential"),
    ("tsunami-zones-regional",   ["Evac_Zone"],              "regional tsunami zone"),
]


def at_point(dataset, lat, lng, out_fields):
    """Features whose geometry contains this point."""
    collection = wcc_gis.query(dataset, out_fields=out_fields, extra={
        "geometry": f"{lng},{lat}",
        "geometryType": "esriGeometryPoint",
        "inSR": 4326,
        "spatialRel": "esriSpatialRelIntersects",
    })
    return collection.get("features") or []


for place, (lat, lng) in PLACES.items():
    print(f"\n{place}  ({lat}, {lng})")
    for dataset, fields, label in HAZARDS:
        try:
            hits = at_point(dataset, lat, lng, fields)
        except wcc_gis.GisError as err:
            print(f"  {label:<26} could not check — {str(err)[:44]}")
            continue
        if not hits:
            print(f"  {label:<26} outside")
            continue
        props = hits[0].get("properties") or {}
        detail = ", ".join(f"{k}={v}" for k, v in list(props.items())[:3] if v not in (None, " "))
        print(f"  {label:<26} INSIDE   {detail}")

print("\nThese are planning overlays, not a live assessment of anywhere.")
