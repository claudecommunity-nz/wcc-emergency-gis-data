#!/usr/bin/env python3
"""03 — Get GeoJSON, clipped to Wellington, and save it.

`geojson()` returns a FeatureCollection you can hand straight to MapLibre,
Leaflet, or geopandas. `bbox` filters server-side, so you download only what
you need.

    python3 examples/03_geojson_for_a_map.py
"""
import json
from pathlib import Path

import _bootstrap  # noqa: F401
import wcc_gis

OUT = Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)

for dataset in ("tsunami-evacuation-zones", "earthquake-prone-buildings"):
    everywhere = wcc_gis.count(dataset)
    collection = wcc_gis.geojson(dataset, bbox=wcc_gis.WELLINGTON)
    here = len(collection["features"])

    path = OUT / f"{dataset}.geojson"
    path.write_text(json.dumps(collection))
    size_kb = path.stat().st_size / 1024
    print(f"{dataset}")
    print(f"  {here} of {everywhere} features fall inside the Wellington bbox")
    print(f"  wrote {path.relative_to(Path.cwd())} ({size_kb:.0f} KB)")

print("\nDrop either file into geojson.io to look at it.")
