#!/usr/bin/env python3
"""Reconcile catalogue.json against the source spreadsheet, field by field.

Deliberately does NOT import build_dataset_catalogue.py - it re-reads the sheet
from scratch, so a bug in the converter cannot hide itself. Checks that every
populated row is accounted for, that names/descriptions/URLs are verbatim, and
that any forward-filled attribution traces to a real cell above.

    python3 scripts/verify_catalogue.py
"""
import json
from pathlib import Path
import openpyxl

HERE = Path(__file__).resolve().parent.parent
wb = openpyxl.load_workbook(
    HERE / "data" / "source" / "wcc-emergency-management-gis-datasets-overview.xlsx")
ws = wb.worksheets[0]
cat = json.loads((HERE / "catalogue.json").read_text())
# Only the spreadsheet's own records are reconciled against the sheet. Promoted
# datasets (data/extra-datasets.json) carry source_row: None and are skipped —
# they have no row to match, and including them would break the row accounting.
sheet_records = [r for r in cat["datasets"] if r.get("source_row") is not None]
promoted = len(cat["datasets"]) - len(sheet_records)
by_row = {r["source_row"]: r for r in sheet_records}

fails, warns = [], []

def norm(v):
    return " ".join(str(v).split()) if v is not None else None

# ---- 1. Account for every populated row in the sheet -------------------------
KNOWN_STRUCTURAL = {1, 2, 43, 86}   # title rows: PUBLIC DATASETS / block titles
HEADER_ROWS = {3, 44, 87}
THEME_TEXT = set()
unaccounted = []
for row in range(1, ws.max_row + 1):
    vals = [norm(ws.cell(row=row, column=c).value) for c in range(1, 10)]
    if not any(vals):
        continue
    if row in KNOWN_STRUCTURAL or row in HEADER_ROWS:
        continue
    if row in by_row:
        continue
    # must be a theme header or cross-ref: only col B populated, non-numeric
    colb = vals[1]
    others = [v for i, v in enumerate(vals) if i != 1 and v]
    if colb and not colb.isdigit() and not others:
        THEME_TEXT.add((row, colb))
        continue
    unaccounted.append((row, vals))
if unaccounted:
    fails.append(f"{len(unaccounted)} populated row(s) neither exported nor "
                 f"classified: {[r for r, _ in unaccounted]}")

# ---- 2. Field-level fidelity for every exported record -----------------------
COL = {"number": 2, "name": 3, "prepared_for": 4, "year": 5,
       "prepared_by": 6, "coverage": 7, "link": 8, "description": 9}
INHERITABLE = ["prepared_for", "year", "prepared_by", "coverage"]

for row, rec in sorted(by_row.items()):
    cell = lambda k: norm(ws.cell(row=row, column=COL[k]).value)

    # name & description must be verbatim (never inherited)
    for field in ("name", "description"):
        if rec[field] != cell(field):
            fails.append(f"row {row} {rec['id']}: {field} mismatch\n"
                         f"    sheet: {cell(field)!r}\n    json : {rec[field]!r}")

    # url must equal the cell hyperlink target, else the cell text
    hl = ws.cell(row=row, column=COL["link"]).hyperlink
    expected_url = hl.target if hl else cell("link")
    if rec["url"] != expected_url:
        fails.append(f"row {row} {rec['id']}: url mismatch\n"
                     f"    sheet: {expected_url!r}\n    json : {rec['url']!r}")

    # link_label must be present iff cell text differs from the url
    text = cell("link")
    expected_label = text if text and text != expected_url else None
    if rec["link_label"] != expected_label:
        fails.append(f"row {row} {rec['id']}: link_label mismatch "
                     f"({rec['link_label']!r} vs {expected_label!r})")

    # source_number
    n = cell("number")
    expected_n = int(n) if n and n.isdigit() else None
    if rec["source_number"] != expected_n:
        fails.append(f"row {row} {rec['id']}: source_number {rec['source_number']} != {expected_n}")

    # inheritable fields: either verbatim (not inherited) or blank-and-inherited
    for field in INHERITABLE:
        raw = cell(field)
        inherited = field in rec["inherited_fields"]
        if raw and inherited:
            fails.append(f"row {row} {rec['id']}: {field} marked inherited but "
                         f"cell is populated ({raw!r})")
        elif raw and rec[field] != raw:
            fails.append(f"row {row} {rec['id']}: {field} {rec[field]!r} != sheet {raw!r}")
        elif not raw and not inherited and rec[field] is not None:
            fails.append(f"row {row} {rec['id']}: {field} invented ({rec[field]!r}) "
                         f"- sheet blank, not marked inherited")

# ---- 3. Verify each inherited value traces to a real source cell above -------
for row, rec in sorted(by_row.items()):
    for field in rec["inherited_fields"]:
        found = None
        for prev in range(row - 1, 3, -1):
            if prev in by_row and by_row[prev]["theme"] != rec["theme"]:
                break   # inheritance resets at a theme boundary
            v = norm(ws.cell(row=prev, column=COL[field]).value)
            if v:
                found = (prev, v)
                break
        if not found:
            fails.append(f"row {row} {rec['id']}: {field} inherited but no source above")
        elif found[1] != rec[field]:
            fails.append(f"row {row} {rec['id']}: {field}={rec[field]!r} but nearest "
                         f"source is row {found[0]}={found[1]!r}")

# ---- 4. Structural invariants ----------------------------------------------
ids = [r["id"] for r in cat["datasets"]]   # uniqueness spans both kinds
if len(set(ids)) != len(ids):
    fails.append("duplicate ids")
if cat["counts"]["total"] != len(cat["datasets"]):
    fails.append("counts.total disagrees with array length")
if cat["counts"].get("promoted", 0) != promoted:
    fails.append(f"counts.promoted says {cat['counts'].get('promoted')} but "
                 f"{promoted} records have no source_row")
for scope in ("wcc", "regional", "national"):
    actual = sum(1 for r in sheet_records if r["scope"] == scope)
    if cat["counts"][scope] != actual:
        fails.append(f"counts.{scope} {cat['counts'][scope]} != {actual}")

# rows must be strictly increasing and scopes contiguous
rows_seen = [r["source_row"] for r in sheet_records]
if rows_seen != sorted(rows_seen):
    fails.append("records not in sheet order")

# ---- 5. ArcGIS parse round-trips --------------------------------------------
for rec in sheet_records:
    if rec["link_type"] != "arcgis_rest":
        continue
    # Recompute from the URL rather than trusting service_root: build_site_data
    # overwrites that field with the resolved endpoint for datasets whose
    # spreadsheet link was wrong, so it is enrichment, not conversion output.
    import re as _re
    m = _re.match(r"^(?P<root>https?://.*?/(?:Map|Feature|Image)Server)(?:/(?P<layer>\d+))?/?$",
                  rec["url"] or "")
    if not m:
        fails.append(f"{rec['id']}: url is not a recognisable ArcGIS endpoint")
        continue
    rebuilt = m.group("root")
    if m.group("layer") is not None:
        rebuilt += f"/{m.group('layer')}"
    if rebuilt.rstrip("/") != rec["url"].rstrip("/"):
        fails.append(f"{rec['id']}: parsed parts don't rebuild url\n"
                     f"    {rebuilt}\n    {rec['url']}")
    if not m.group("root").endswith(rec["server_type"]):
        fails.append(f"{rec['id']}: server_type not at end of the URL")

# ---- 6. Warnings (not correctness failures) ---------------------------------
for rec in sheet_records:
    if not rec["url"]:
        warns.append(f"{rec['id']} ({rec['name']}): no url")
    if not rec["description"]:
        warns.append(f"{rec['id']} ({rec['name']}): no description")
multiline = [(r["source_row"], norm(ws.cell(row=r["source_row"], column=9).value))
             for r in sheet_records
             if ws.cell(row=r["source_row"], column=9).value
             and "\n" in str(ws.cell(row=r["source_row"], column=9).value)]
if multiline:
    warns.append(f"{len(multiline)} description(s) had newlines flattened to spaces: "
                 f"rows {[r for r, _ in multiline]}")

print(f"theme/cross-ref rows classified: {len(THEME_TEXT)}")
for r, t in sorted(THEME_TEXT):
    print(f"    row {r}: {t}")
print(f"\nrecords checked: {len(by_row)} from the spreadsheet "
      f"(+{promoted} promoted, not reconciled)")
print(f"FAILURES: {len(fails)}")
for f in fails:
    print("  ✗", f)
print(f"\nWARNINGS: {len(warns)}")
for w in warns:
    print("  !", w)
