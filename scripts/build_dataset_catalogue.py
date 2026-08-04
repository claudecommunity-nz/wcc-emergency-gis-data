#!/usr/bin/env python3
"""Convert the WCC Emergency Management GIS overview spreadsheet into a flat JSON catalogue.

The source workbook is one sheet holding three stacked tables (WCC / Regional /
National), each subdivided by hazard-theme header rows. This flattens all of it
into one list of dataset records, resolves hyperlink targets (several cells show
a link *label* rather than the URL), conservatively forward-fills attribution
columns left blank to mean "same as above", and parses ArcGIS REST endpoints
into parts.

Usage: python3 build_dataset_catalogue.py
"""

import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

import openpyxl

HERE = Path(__file__).resolve().parent.parent
SOURCE = HERE / "data" / "source" / "wcc-emergency-management-gis-datasets-overview.xlsx"
OUTPUT = HERE / "catalogue.json"
NAMES = HERE / "data" / "dataset-names.json"
EXTRAS = HERE / "data" / "extra-datasets.json"
SUPPLEMENTARY = HERE / "data" / "sources-supplementary.json"

# Row at which each scope block's header sits; data runs until the next block.
SCOPES = [
    {"key": "wcc", "label": "WCC datasets", "authority": "Wellington City Council",
     "header_row": 3, "last_row": 41},
    {"key": "regional", "label": "Regional", "authority": "Greater Wellington Regional Council",
     "header_row": 44, "last_row": 84},
    {"key": "national", "label": "National", "authority": "National agencies",
     "header_row": 87, "last_row": 98},
]

# Hazard-theme header rows are written into the "#" column (not the name column),
# with every other column on the row left empty.
THEME_SLUGS = {
    "sea level rise": "sea_level_rise",
    "regional storm surge": "storm_surge",
    "coastal inundation": "coastal_inundation",
    "flood data": "flood",
    "landslides": "landslide",
    "earthquake hazard data": "earthquake",
    "climate data": "climate",
    "other useful data": "other",
}

# Columns are 1-indexed; column A is an empty gutter.
COL = {"number": 2, "name": 3, "prepared_for": 4, "year": 5,
       "prepared_by": 6, "coverage": 7, "link": 8, "description": 9}

# Blank-means-inherit-from-above applies to these only. Name/link/description
# are never inherited: a blank there means the row genuinely has none.
INHERITABLE = ["prepared_for", "year", "prepared_by", "coverage"]

REST_RE = re.compile(
    r"^(?P<root>https?://[^/]+/.*?/rest/services/(?P<service>.+?)/"
    r"(?P<server>MapServer|FeatureServer|ImageServer))"
    r"(?:/(?P<layer>\d+))?/?$",
    re.IGNORECASE,
)


def clean(value):
    """Normalise a cell into a trimmed string, or None if effectively empty."""
    if value is None:
        return None
    text = " ".join(str(value).split())
    return text or None


def parse_link(url):
    """Classify a link and, for ArcGIS REST endpoints, break it into parts."""
    if not url:
        return {"link_type": None}
    host = urlsplit(url).netloc.lower()
    match = REST_RE.match(url)
    if match:
        layer = match.group("layer")
        return {
            "link_type": "arcgis_rest",
            "host": host,
            "service_root": match.group("root"),
            "service_path": match.group("service"),
            "server_type": match.group("server"),
            "layer_id": int(layer) if layer is not None else None,
        }
    if "arcgis.com" in host:
        return {"link_type": "arcgis_portal", "host": host}
    return {"link_type": "web", "host": host}


def is_label_only_row(cells):
    """True when the only populated cell is the "#" column holding text, not a number.

    Both hazard-theme headers and "See Regional" cross-references take this shape.
    """
    if not cells["number"] or cells["number"].isdigit():
        return False
    return not any(cells[key] for key in cells if key != "number")


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")


def build():
    workbook = openpyxl.load_workbook(SOURCE)
    sheet = workbook.worksheets[0]

    datasets = []
    notes = []

    for scope in SCOPES:
        theme = None
        theme_label = None
        carried = {key: None for key in INHERITABLE}

        for row in range(scope["header_row"] + 1, scope["last_row"] + 1):
            cells = {key: clean(sheet.cell(row=row, column=col).value)
                     for key, col in COL.items()}
            if not any(cells.values()):
                continue

            if is_label_only_row(cells):
                label = cells["number"]
                # Cross-reference rows ("See Regional") point at another block.
                if label.lower().startswith("see "):
                    notes.append(
                        f"Row {row}: theme '{theme_label}' under {scope['key']} "
                        f"is a cross-reference ('{label}'), not a dataset."
                    )
                    continue
                theme_label = label
                theme = THEME_SLUGS.get(label.lower().rstrip(" ,"), slugify(label))
                # A new theme block restarts inheritance.
                carried = {key: None for key in INHERITABLE}
                continue

            if not cells["name"]:
                continue

            link_cell = sheet.cell(row=row, column=COL["link"])
            url = (link_cell.hyperlink.target if link_cell.hyperlink
                   else cells["link"])
            label = cells["link"]
            # Only keep the label when it isn't just the URL repeated.
            link_label = label if label and label != url else None

            link = parse_link(url)

            # A blank cell means "same as above" only when this row is a sibling
            # layer of the same published service as the row the value came from
            # (e.g. the 21 climate layers on one MapServer). Across a service
            # boundary a blank is just a gap: filling it would assert authorship
            # nobody wrote down, so it stays null.
            service = link.get("service_root")
            inherited = []
            for key in INHERITABLE:
                if cells[key]:
                    carried[key] = (cells[key], service)
                elif carried[key] and service and carried[key][1] == service:
                    cells[key] = carried[key][0]
                    inherited.append(key)

            record = {
                "id": None,          # filled from dataset-names.json below
                "scope": scope["key"],
                "authority": scope["authority"],
                "theme": theme,
                "theme_label": theme_label,
                "source_number": (int(cells["number"])
                                  if cells["number"] and cells["number"].isdigit()
                                  else None),
                "source_row": row,
                "name": cells["name"],
                "description": cells["description"],
                "prepared_for": cells["prepared_for"],
                "prepared_by": cells["prepared_by"],
                "year": cells["year"],
                "coverage": cells["coverage"],
                "url": url,
                "link_label": link_label,
                "inherited_fields": inherited,
            }
            record.update(link)
            datasets.append(record)


    # Identity lives outside the converter, matched on the spreadsheet row so the
    # mapping stays checkable. The sheet's own wording stays in "name".
    curated = (json.loads(NAMES.read_text())["names"] if NAMES.exists() else {})
    by_row = {entry["source_row"]: (ident, entry) for ident, entry in curated.items()}
    for record in datasets:
        ident, entry = by_row.get(record["source_row"], (None, {}))
        record["id"] = ident or slugify(record["name"]).replace("_", "-")
        record["display_name"] = entry.get("display_name") or record["name"]
        if entry.get("note"):
            record["name_note"] = entry["note"]
    unnamed = [r["id"] for r in datasets if r["source_row"] not in by_row]
    if unnamed:
        notes.append(f"No curated identity for rows: {', '.join(unnamed)} "
                     f"(id derived from the spreadsheet wording).")

    # Researched datasets that are not in the spreadsheet but matter enough to be
    # addressable like anything else. source_row stays None, which is how
    # verify_catalogue.py knows to reconcile only the sheet's own records.
    if EXTRAS.exists():
        supp = (json.loads(SUPPLEMENTARY.read_text()).get("extra", {})
                if SUPPLEMENTARY.exists() else {})
        for extra in json.loads(EXTRAS.read_text())["datasets"]:
            source = supp.get(extra["supplementary_key"])
            if source is None:
                raise SystemExit(
                    f"{extra['id']}: no '{extra['supplementary_key']}' in "
                    f"sources-supplementary.json — that file holds the verified "
                    f"endpoints, so the key must match.")
            url = source.get("endpoint") or source.get("base_url")
            # A service publishing several layers cannot resolve itself; the
            # promotion says which one it means.
            layer = extra.get("layer", source.get("layer"))
            if url and layer is not None and not url.rstrip("/").split("/")[-1].isdigit():
                url = f"{url.rstrip('/')}/{layer}"
            if not url or "rest/services" not in url:
                raise SystemExit(
                    f"{extra['id']}: {extra['supplementary_key']} has no ArcGIS "
                    f"endpoint to promote ({url!r}).")
            record = {
                "id": extra["id"], "scope": extra["scope"],
                "authority": extra["authority"], "theme": extra.get("theme"),
                "theme_label": extra.get("theme_label"),
                "source_number": None, "source_row": None,
                "name": extra["display_name"], "display_name": extra["display_name"],
                "description": extra.get("description"),
                "prepared_for": extra.get("prepared_for"),
                "prepared_by": extra.get("prepared_by"),
                "year": extra.get("year"), "coverage": extra.get("coverage"),
                "url": url, "link_label": None, "inherited_fields": [],
                "from_spreadsheet": False,
                "supplementary_key": extra.get("supplementary_key"),
            }
            if extra.get("licence_note"):
                record["licence_note"] = extra["licence_note"]
            record.update(parse_link(url))
            datasets.append(record)

    for record in datasets:
        record.setdefault("from_spreadsheet", True)

    duplicates = [k for k, n in Counter(r["id"] for r in datasets).items() if n > 1]
    if duplicates:
        raise SystemExit(f"Ids must be unique; duplicated: {duplicates}")

    missing_links = [r["id"] for r in datasets if not r["url"]]
    if missing_links:
        notes.append(f"No link in source for: {', '.join(missing_links)}")

    untyped = sorted({r["scope"] for r in datasets if not r["theme"]})
    if untyped:
        notes.append(
            f"No hazard-theme headers in the source for scope(s): "
            f"{', '.join(untyped)} — theme is null there rather than guessed."
        )


    numbering = Counter((r["scope"], r["source_number"]) for r in datasets)
    duplicates = [key for key, count in numbering.items()
                  if count > 1 and key[1] is not None]
    for scope_key, number in duplicates:
        notes.append(
            f"Source numbering reuses #{number} within the {scope_key} block; "
            f"use 'id' as the stable key, not 'source_number'."
        )

    return {
        "source_file": SOURCE.name,
        "source_sheet": sheet.title.strip(),
        "description": (
            "Public GIS datasets referenced by Wellington City Council Emergency "
            "Management, spanning city, regional and national scopes."
        ),
        "counts": {
            "total": len(datasets),
            "from_spreadsheet": sum(1 for r in datasets if r.get("from_spreadsheet")),
            "promoted": sum(1 for r in datasets if not r.get("from_spreadsheet")),
            # The three scope counts describe the spreadsheet's own blocks, so
            # they exclude promoted datasets — that is what verify_catalogue
            # reconciles against the sheet.
            **{scope["key"]: sum(1 for r in datasets
                                 if r["scope"] == scope["key"] and r.get("from_spreadsheet"))
               for scope in SCOPES},
        },
        "field_notes": {
            "id": "The dataset's identifier - short, readable, unique. Use this everywhere.",
            "name": "The spreadsheet's own wording, verbatim.",
            "display_name": "Curated readable name from dataset-names.json. Prefer this in UI.",
            "slug": "URL-safe form of display_name.",
            "name_note": "Why the display name differs, where that isn't obvious.",
            "coverage": (
                "From the 'Resolution' column (headed 'Scale' in the National "
                "block). In practice it records extent, not resolution."
            ),
            "inherited_fields": (
                "Fields filled from a row above rather than stated on the row "
                "itself. Only applied between sibling layers of the same "
                "service_root; elsewhere a blank cell stays null."
            ),
            "link_label": "Original cell text, kept only where it wasn't the URL.",
        },
        "conversion_notes": notes,
        "datasets": datasets,
    }


if __name__ == "__main__":
    catalogue = build()
    OUTPUT.write_text(json.dumps(catalogue, indent=2, ensure_ascii=False) + "\n")
    print(f"Wrote {OUTPUT.name}: {catalogue['counts']}")
    for note in catalogue["conversion_notes"]:
        print(f"  note: {note}")
