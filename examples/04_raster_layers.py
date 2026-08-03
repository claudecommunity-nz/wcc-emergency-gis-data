#!/usr/bin/env python3
"""04 — Raster layers have no features. Ask for a picture instead.

A quarter of the catalogue is raster: climate projections, slope, sea level
rise, storm surge. They advertise a Query capability and then refuse it. The
SDK detects this and tells you what to do rather than surfacing ArcGIS's
"Invalid or missing input parameters".

    python3 examples/04_raster_layers.py
"""
import urllib.request
from pathlib import Path

import _bootstrap  # noqa: F401
import wcc_gis

OUT = Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)

# What the SDK says when you try to query one.
try:
    wcc_gis.features("slope-degrees", limit=1)
except wcc_gis.GisError as err:
    print("Querying a raster:\n ", str(err).replace("\n", "\n  "), "\n")

# The export endpoint takes a bbox and gives you a PNG.
def render(dataset, layer, bbox, name):
    root = wcc_gis._layer_url(dataset, layer).rsplit("/", 1)[0]
    west, south, east, north = bbox
    url = (f"{root}/export?bbox={west},{south},{east},{north}"
           f"&bboxSR=4326&imageSR=4326&size=900,600&layers=show:{layer}"
           f"&format=png32&transparent=true&f=image")
    path = OUT / name
    with urllib.request.urlopen(url, timeout=60) as response:
        path.write_bytes(response.read())
    print(f"  {path.relative_to(Path.cwd())}  ({path.stat().st_size / 1024:.0f} KB)")
    return path

print("Rendering:")
render("slope-degrees", 0, wcc_gis.WELLINGTON, "slope.png")
render("climate-hot-days", wcc_gis.sublayers("climate-hot-days")[0]["id"],
       (174.2, -41.7, 176.4, -40.6), "hot-days.png")
print("\nTransparent PNGs — coloured areas are where the layer has values.")
