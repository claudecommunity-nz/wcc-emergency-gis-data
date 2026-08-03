#!/usr/bin/env python3
"""08 — Put it together: a situation report for one suburb.

Combines four sources — static hazard overlays, building stock, live river
telemetry and sea-level-rise projections — into something a duty officer could
actually read. This is roughly the shape of a hackathon module.

    python3 examples/08_situation_report.py [lat] [lng] [name]
"""
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta

import _bootstrap  # noqa: F401
import wcc_gis

# NIWA hosts the sea-level-rise lookup table openly: relative rise in metres by
# scenario, year and local vertical land movement. No key needed.
SLR_TABLE = ("https://services3.arcgis.com/fp1tibNcN9mbExhG/arcgis/rest/services/"
             "SLRprojectionTable_varispacing/FeatureServer/0/query")


def intersects(dataset, lat, lng, out_fields="*", **kw):
    collection = wcc_gis.query(dataset, out_fields=out_fields, extra={
        "geometry": f"{lng},{lat}", "geometryType": "esriGeometryPoint",
        "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
    }, **kw)
    return collection.get("features") or []


def nearby(dataset, lat, lng, metres, out_fields="*"):
    """Everything within a radius — ArcGIS does the buffering server-side."""
    collection = wcc_gis.query(dataset, out_fields=out_fields, extra={
        "geometry": f"{lng},{lat}", "geometryType": "esriGeometryPoint",
        "inSR": 4326, "spatialRel": "esriSpatialRelIntersects",
        "distance": metres, "units": "esriSRUnit_Meter",
    })
    return collection.get("features") or []


def sea_level_rise(vlm_mm_per_year, year=2100, ssp=2, base_year=2020):
    """Look up projected relative sea-level rise for a local subsidence rate."""
    where = (f"SSP={ssp} AND Year={year} AND Base_year={base_year} "
             f"AND VLM={round(vlm_mm_per_year, 1)}")
    url = f"{SLR_TABLE}?where={urllib.parse.quote(where)}&outFields=RSLR&f=json"
    with urllib.request.urlopen(url, timeout=45) as response:
        rows = json.load(response).get("features") or []
    return rows[0]["attributes"]["RSLR"] if rows else None


# Identifiers tell a reader nothing — report the fields that carry meaning.
NOISE = {"objectid", "objectid_1", "fid", "shape", "shape_area", "shape_length",
         "shape__area", "shape__length", "globalid"}


def meaningful(props):
    return {k: v for k, v in (props or {}).items()
            if k.lower() not in NOISE and v not in (None, "", " ")}


def is_fresh(timestamp, max_age_hours=12):
    """Hilltop will happily return a 1994 reading for a decommissioned gauge.

    A response is not the same as a current one — check the timestamp.
    """
    try:
        when = datetime.fromisoformat(timestamp)
    except ValueError:
        return False
    return datetime.now() - when < timedelta(hours=max_age_hours)


def nearest_gauge_with_data(lat, lng, tries=12):
    """Closest telemetry site that is actually reporting, right now.

    The nearest gauge is often a met station with nothing current, or a retired
    one whose last reading is decades old, so walk outwards until one is fresh.
    """
    ranked = sorted(wcc_gis.hilltop_sites(),
                    key=lambda s: (s["lat"] - lat) ** 2 + (s["lng"] - lng) ** 2)
    for site in ranked[:tries]:
        for measurement in ("Flow", "Stage", "Rainfall"):
            try:
                readings = wcc_gis.hilltop_data(site["site"], measurement, "PT2H")
            except wcc_gis.GisError:
                continue
            if readings and is_fresh(readings[-1]["time"]):
                units = wcc_gis.hilltop_units(site["site"], measurement) or ""
                return site, measurement, readings[-1], units
    return ranked[0], None, None, ""


def report(lat, lng, place):
    line = "=" * 68
    print(f"{line}\nSITUATION REPORT — {place}\n  {lat}, {lng}\n{line}")

    print("\nHAZARD OVERLAYS")
    for dataset, label in (("tsunami-evacuation-zones", "Tsunami evacuation"),
                           ("liquefaction-regional", "Liquefaction"),
                           ("tsunami-zones-regional", "Tsunami (regional)")):
        try:
            hits = intersects(dataset, lat, lng)
        except wcc_gis.GisError as err:
            print(f"  {label:<22} unavailable ({str(err)[:38]})")
            continue
        if hits:
            props = meaningful(hits[0].get("properties"))
            detail = ", ".join(f"{k}={v}" for k, v in list(props.items())[:2])
            print(f"  {label:<22} IN ZONE — {detail or 'no attributes published'}")
        else:
            print(f"  {label:<22} outside")

    print("\nBUILDING STOCK")
    try:
        epb = nearby("earthquake-prone-buildings", lat, lng, 1000, ["OBJECTID"])
        print(f"  Earthquake-prone buildings within 1 km: {len(epb)}")
    except wcc_gis.GisError as err:
        print(f"  Earthquake-prone buildings: unavailable ({str(err)[:40]})")

    print("\nLIVE TELEMETRY")
    gauge, measurement, reading, units = nearest_gauge_with_data(lat, lng)
    if reading:
        print(f"  Nearest reporting gauge: {gauge['site']}")
        print(f"    {measurement}: {reading['value']:,.2f} {units} at "
              f"{reading['time'].replace('T', ' ')}")
    else:
        print(f"  Nearest gauge: {gauge['site']} — nothing reporting nearby")

    print("\nSEA LEVEL RISE (SSP2-4.5, relative to 2020)")
    for vlm in (-3.1, -1.0):
        metres = sea_level_rise(vlm, year=2100)
        if metres is not None:
            print(f"  by 2100 at {vlm:+.1f} mm/yr land movement: {metres:.2f} m")

    print(f"\n{line}")
    print("Planning layers and modelled projections — not an operational")
    print("assessment. In an emergency call 111.")


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) >= 2:
        report(float(args[0]), float(args[1]), args[2] if len(args) > 2 else "Custom location")
    else:
        report(-41.2790, 174.7804, "Wellington Railway Station")
