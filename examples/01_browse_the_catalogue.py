#!/usr/bin/env python3
"""01 — What's in here?

Nothing hits the network: the catalogue is a local file. Start here to find the
dataset id you want, then use that id everywhere else.

    python3 examples/01_browse_the_catalogue.py
"""
import _bootstrap  # noqa: F401
import wcc_gis

print(f"{len(wcc_gis.datasets())} datasets\n")

# Free-text search across names, descriptions and themes.
print("Anything to do with tsunami:")
for d in wcc_gis.search("tsunami"):
    print(f"  {d['id']:<26} {d['display_name']}")

# Filter instead of search: scope is wcc / regional / national.
print("\nWellington City flood datasets:")
for d in wcc_gis.search(scope="wcc", theme="flood"):
    print(f"  {d['id']:<26} {d['display_name']}")

# ids() takes the same filters and returns just the ids.
print(f"\nQueryable ArcGIS layers: {len(wcc_gis.ids(queryable=True))}")

# Every record carries its provenance, straight from the council spreadsheet.
d = wcc_gis.get("earthquake-prone-buildings")
print(f"\n{d['display_name']}")
print(f"  prepared by : {d['prepared_by']}")
print(f"  coverage    : {d['coverage']}")
print(f"  source row  : {d['source_row']} of the WCC spreadsheet")
print(f"  description : {(d['description'] or '')[:90]}…")
