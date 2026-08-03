#!/usr/bin/env python3
"""05 — Live telemetry: what the rivers are doing right now.

Greater Wellington's Hilltop server gives 5-minute observations from 2,787
gauges, and its coordinates are already WGS84. This is the only genuinely
real-time source in the catalogue.

    python3 examples/05_live_river_gauges.py
"""
import _bootstrap  # noqa: F401
import wcc_gis

sites = wcc_gis.hilltop_sites()
print(f"{len(sites)} gauges with coordinates\n")

SITE = "Hutt River at Taita Gorge"
print(f"{SITE} records: {', '.join(wcc_gis.hilltop_measurements(SITE)[:6])} …\n")

# Units travel with the reading, so there is nothing to assume and nothing to
# look up separately (flow is m³/sec, stage is mm — not what you would guess).
readings = wcc_gis.hilltop_data(SITE, "Flow", "PT3H")
latest = readings[-1]
units = latest["units"]
print(f"Flow over the last 3 hours — {len(readings)} readings, in {units}")
print(f"  latest : {latest['value']:,.2f} {units} at {latest['time'].replace('T', ' ')}")
print(f"  range  : {min(r['value'] for r in readings):,.2f} – "
      f"{max(r['value'] for r in readings):,.2f} {units}")

# Direction of travel: compare the last half-hour against the half-hour before.
recent = [r["value"] for r in readings[-6:]]
earlier = [r["value"] for r in readings[-12:-6]]
if earlier:
    change = (sum(recent) / len(recent)) - (sum(earlier) / len(earlier))
    # A tolerance, so sensor noise does not read as a trend.
    trend = ("rising" if change > 0.01 else "falling" if change < -0.01 else "steady")
    print(f"  trend  : {trend} ({change:+,.3f} {units} over the last half hour)")

print(f"\nUnits come from the server, on every reading: "
      f"{wcc_gis.hilltop_data(SITE, 'Stage', 'PT1H')[-1]['units']} for stage, "
      f"{units} for flow.")
print("Never assume them — labelling flow as l/s is wrong by a factor of 1000.")
