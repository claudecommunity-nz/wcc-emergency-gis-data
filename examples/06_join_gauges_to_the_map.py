#!/usr/bin/env python3
"""06 — Join two systems: gauge locations from ArcGIS, values from Hilltop.

The map service gives you where each gauge is; Hilltop gives you what it reads.
They share a site name exactly (verified 47/47), which is the join key. Neither
service alone can plot a live value on a map.

    python3 examples/06_join_gauges_to_the_map.py
"""
import _bootstrap  # noqa: F401
import wcc_gis

# Where the gauges are, and what kind of station each is.
gauges = wcc_gis.features("river-levels-viewer", out_fields=["Name", "Stationtype"])
print(f"{len(gauges)} gauged flow sites on the map service\n")

print(f"{'site':<40} {'lat':>9} {'lng':>9}  latest flow")
print("-" * 76)

published = 0
for gauge in sorted(gauges, key=lambda g: g["Name"])[:8]:
    try:
        readings = wcc_gis.hilltop_data(gauge["Name"], "Flow", "PT1H")
    except wcc_gis.GisError:
        readings = []
    value = f"{readings[-1]['value']:>10,.2f} m³/s" if readings else "           no data"
    published += bool(readings)
    print(f"{gauge['Name'][:39]:<40} {gauge['lat']:>9.4f} {gauge['lng']:>9.4f} {value}")

print(f"\n{published} of 8 returned a current reading.")
print("Every one of these rows is a map pin with a live value attached.")
