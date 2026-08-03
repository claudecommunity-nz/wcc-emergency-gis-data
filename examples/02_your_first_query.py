#!/usr/bin/env python3
"""02 — Pull real features.

`features()` returns plain dicts: every attribute, plus lat/lng you can plot.
Coordinates come back as WGS84 because the SDK always asks for outSR=4326 —
the services themselves publish in NZTM2000 (metres), which will not plot.

    python3 examples/02_your_first_query.py
"""
import _bootstrap  # noqa: F401
import wcc_gis

DATASET = "tsunami-evacuation-zones"

# Look before you leap: what does this layer hold, and how big is it?
meta = wcc_gis.info(DATASET)
print(f"{meta['name']} — {meta['geometry_type']}")
print(f"  fields: {', '.join(f['name'] for f in meta['fields'][:6])} …")
print(f"  max records per request: {meta['max_record_count']}")
print(f"  features: {wcc_gis.count(DATASET)}\n")

# Only the columns you need — smaller responses, faster loops.
for row in wcc_gis.features(DATASET, out_fields=["Zone_Class", "Location"], limit=5):
    print(f"  zone {row['Zone_Class']}  {row['Location']:<28} {row['lat']:.4f}, {row['lng']:.4f}")

# `where` is plain SQL against the attributes.
red = wcc_gis.count(DATASET, where="Zone_Class = 1")
print(f"\nZone 1 (the shore exclusion zone): {red} polygons")
