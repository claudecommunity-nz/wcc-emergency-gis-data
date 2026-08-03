#!/usr/bin/env python3
"""07 — Point-in-polygon: which hazards apply at a given location?

`at=(lat, lng)` asks which features contain a point; `near=(lat, lng, metres)`
asks what is within a radius. Anything the SDK does not wrap still goes through
`extra={}`, which is why it can stay small.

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
    return wcc_gis.query(dataset, out_fields=out_fields,
                         at=(lat, lng)).get("features") or []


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
