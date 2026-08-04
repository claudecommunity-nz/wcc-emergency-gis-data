# Wellington emergency management GIS data

### 🔎 **[Explore the datasets →](https://claudecommunity-nz.github.io/wcc-emergency-gis-data/)**

The public GIS datasets Wellington City Council Emergency Management shared for
the Impact Lab hackathon — catalogued, checked, and made queryable in about a
minute.

**74 datasets**: the 67 from the Council's spreadsheet — flood, landslide,
earthquake, tsunami, coastal inundation, climate — plus 7 researched and
promoted because a hackathon about emergency response needs them: where people
shelter, which roads reopen first, who has no power or water, and who is least
able to cope. Plus live river-level and rainfall telemetry.

> Hackathon material. These are hazard-planning layers, not live emergency
> information. **In an emergency call 111.**
>
> This is a community catalogue of Wellington City Council's **public** data,
> assembled for the Impact Lab hackathon. It is not published by, endorsed by,
> or maintained by the Council.

---

## Start here

**Browse it** → **https://claudecommunity-nz.github.io/wcc-emergency-gis-data/**

Search the catalogue, see what each dataset returns, and run a real query against
any of it — no key, no signup, no backend. There's a *Check all endpoints* button
that tests every service live from your browser. (Runs locally too: `cd site &&
python3 -m http.server`.)

**Query it** → copy [`wcc_gis.py`](wcc_gis.py) and [`catalogue.json`](catalogue.json)
into your project. One file, standard library only, nothing to install.

```python
import wcc_gis

wcc_gis.ids("tsunami")                              # find datasets
wcc_gis.info("tsunami-evacuation-zones")            # fields, geometry, limits
wcc_gis.count("tsunami-evacuation-zones")           # 19

# Rows with lat/lng, already WGS84. Read them as dicts or as attributes.
row = wcc_gis.features("tsunami-evacuation-zones", limit=1)[0]
row["Zone_Class"], row.lat, row.lng

# Ask spatially: what contains this point, what is within a radius.
wcc_gis.features("tsunami-evacuation-zones", at=(-41.2790, 174.7804))
wcc_gis.count("earthquake-prone-buildings", near=(-41.2790, 174.7804, 1000))
wcc_gis.geojson("footpaths", bbox=wcc_gis.WELLINGTON)      # into MapLibre

# Big layers: one request is capped by the server, so page.
wcc_gis.all_features("soil-classification-regional")       # all 4,719
for row in wcc_gis.iter_features("footpaths"):             # streams 8,130
    ...

wcc_gis.image_url("slope-degrees")                  # rasters draw, not query
wcc_gis.hilltop_sites()                             # 2,787 live river gauges
wcc_gis.hilltop_data("Hutt River at Taita Gorge", "Flow")[-1]
# {'time': ..., 'value': 11.48, 'units': 'm³/sec', 'measurement': 'Flow', ...}
```

Every result is a dict — hand it to `json.dumps`, geopandas or MapLibre
unchanged — and also supports attribute access. Readings carry their own units,
because they differ per measurement and guessing is a 1000× error.

**Learn it** → [`examples/`](examples/) is nine runnable scripts, simple to
sophisticated. Start at `01`; `09` is a live terminal situation board you can
leave running during the event.

**Read about one** → [`docs/`](docs/README.md) has a page per dataset: provenance,
endpoint, fields with types, supported query parameters, a working URL, and a
real example response.

---

## What you can actually do with each dataset

Not every row is a feature layer you can query. The catalogue is explicit about
which is which, and so is the explorer.

| Kind | Count | What to do |
|---|---:|---|
| **Feature layers** | 45 | Query them. GeoJSON out, WGS84. |
| **Raster layers** | 25 | No features exist — ask the service to draw a PNG. |
| **Other routes** | 4 | Real data, but via WFS / bulk file / another dataset. |

### Promoted datasets

Seven are not from the spreadsheet. They are addressed by id like anything else
and carry `from_spreadsheet: false`:

| id | What it is |
|---|---:|
| `deprivation-2023` | NZDep2023 by SA1 — 1,936 areas in Wellington City. The hazard layers say where; this says who. |
| `emergency-routes` | 429 road segments in post-quake reopening order |
| `community-emergency-hubs` | The 126 places people are told to go |
| `emergency-water-tanks` | 45 tanks for when the reticulated supply fails |
| `water-network-faults` | Live open fault jobs across the network |
| `nema-cap-alerts` | Emergency Mobile Alert broadcast polygons |
| `electricity-outages` | Live national outage points |

The spreadsheet reconciliation is unaffected: `verify_catalogue.py` still checks
exactly 67 records against the sheet and skips the promoted ones, which have no
source row.

---

## Four things that will bite you

**0. A single query is capped, and the cap is silent at the HTTP level.**
`footpaths` has 8,130 features; one request returns 2,000. The SDK sets
`truncated` on every result and gives you `iter_features()` / `all_features()`
to page properly. If you roll your own, check `exceededTransferLimit` —
ArcGIS Server puts it at the top level, ArcGIS Online only under `properties`.


**1. Everything is NZTM2000, not lat/lng.** These services publish in EPSG:2193 —
metres, like `1749234, 5427891`. Request them raw and your pins land off Africa.
Always send `outSR=4326`; `wcc_gis` does it for you.

**2. A quarter of the layers are rasters and cannot be queried.** All 21 climate
projections, both slope layers, sea level rise and storm surge are grids of
values. They advertise a `Query` capability, then return `Invalid or missing
input parameters`. Ask for an image instead:

```
{service}/export?bbox=174.62,-41.36,174.94,-41.14&bboxSR=4326&layers=show:0&format=png32&f=image
```

**3. Many "datasets" are a whole service or a group layer.** You have to pick a
child layer — `wcc_gis` lists them rather than failing:

```python
wcc_gis.sublayers("tsunami-hazard-overlay")
wcc_gis.features("tsunami-hazard-overlay", layer=44, limit=5)
```

**4. Hilltop needs `%20`, never `+`.** The telemetry server answers
`No data for site Hutt+River+at+Taita+Gorge` with HTTP 200 if you use `+`.

---

## Names

Datasets are addressed by a short readable id — `footpaths`,
`earthquake-prone-buildings`, `tsunami-evacuation-zones` — which is also the docs
filename and the sample filename.

The spreadsheet's own wording was often cryptic: five regional datasets were
named just `Tsunami`, `Fault`, `Landslide`, `Liquefaction`, `Slope failure`. Each
record keeps both `name` (the sheet's wording, verbatim, so it stays reconcilable
against the source) and `display_name`.

```
Fault           -> active-faults           NZ Active Faults (1:250k)
Tsunami         -> tsunami-zones-regional  Tsunami Evacuation Zones (Wellington Region, 2019)
Hot days >25C   -> climate-hot-days        Climate projection: hot days over 25°C
                                           (change in days per year)
```

All 21 climate layers gained their units deliberately — they express *projected
change*, not absolute values, and the source names hid that.

---

## Link health

Every endpoint was probed and re-verified. **64 of 67 spreadsheet links work as
given.** Chasing the rest through browser network inspection and the ArcGIS
sharing API turned up data behind all but one:

| Dataset | What was wrong, and what to use |
|---|---|
| [`coastal-erosion-index`](docs/coastal-erosion-index.md) | Linked service is archived and publishes nothing. Data is rehosted under a different NIWA org. |
| [`coastal-hinterland`](docs/coastal-hinterland.md) | Same empty service — but this isn't a separate dataset, it's the `HINTERLAND` column on the CSI layer. |
| [`soil-classification-regional`](docs/soil-classification-regional.md) | No link at all in the sheet. Greater Wellington publishes 4,719 soil polygons. |
| [`groundwater-monitoring`](docs/groundwater-monitoring.md) | The viewer's ArcGIS service is token-gated; an open WFS serves the same data. |
| [`nz-searise`](docs/nz-searise.md) | Portal needs a guest token — but NIWA hosts the projection lookup table openly. |
| [`riskscape-coastal`](docs/riskscape-coastal.md) | Not a dataset. Its hazard layer is [`coastal-flood-1pct-aep`](docs/coastal-flood-1pct-aep.md). |
| [`flood-exposure-map`](docs/flood-exposure-map.md) | Webmap is private. Vector tiles exist but carry no attributes — use `flood-hazard-areas`. |

---

## Live feeds

See [`docs/live-telemetry.md`](docs/live-telemetry.md).

- **Greater Wellington Hilltop** — river level, flow, rainfall. 2,787 gauges with
  WGS84 coordinates, 5-minute observations. Gauge locations come from
  [`river-levels-viewer`](docs/river-levels-viewer.md) and
  [`rainfall-observations`](docs/rainfall-observations.md), which join to Hilltop
  on the site name (verified 47/47).
- MetService warnings ([`metservice-warnings`](docs/metservice-warnings.md)),
  NZTA highway warnings ([`nzta-warnings`](docs/nzta-warnings.md)),
  GNS ShakingLayers ([`shaking-layers`](docs/shaking-layers.md)).

## Additional sources

See [`docs/additional-sources.md`](docs/additional-sources.md) — 60+ further
feeds for the hackathon, each verified 2026-08-04. Highlights:

- **NEMA's open ArcGIS feeds** — the actual Emergency Mobile Alert broadcast
  polygons, and national electricity outages across 18 lines companies. No auth.
- **GeoNet Tilde** — the Wellington Harbour tsunami gauge at 15-second cadence,
  with a detided series that is a ready-made surge/tsunami detector.
- **Live lifelines** — Wellington Electricity outages as plain JSON, Wellington
  Water's 1,509 open fault jobs, Transpower's 5-minute Wellington grid load,
  Cook Strait ferry and airport status.
- **Operational Wellington layers** — WREMO's 126 Community Emergency Hubs, WCC's
  429-segment post-quake road-reopening plan, 45 emergency water tanks.
- Plus population and building layers, key-gated sources worth one signup
  (Metlink realtime, LINZ, Stats NZ), the dead ends already ruled out, and the
  gotchas that will cost other teams an hour.

The strongest of these have structured entries in
[`data/sources-supplementary.json`](data/sources-supplementary.json) under `extra`.

---

## Layout

```
catalogue.json          the catalogue — 67 datasets, readable ids
wcc_gis.py              the SDK — one file, no dependencies
examples/               eight runnable scripts, simple to sophisticated
site/                   the explorer (static, deploys to GitHub Pages)
docs/                   one page per dataset, plus an index
data/
  dataset-names.json          curated ids and titles       (hand-edited)
  sources-supplementary.json  researched endpoints          (hand-edited)
  probe-results.json          liveness + metadata           (generated)
  samples/                    every raw probe response      (generated)
  source/                     the original WCC spreadsheet
scripts/                build and check scripts
```

Only the two files marked *hand-edited* are written by a person. Everything else
regenerates:

```bash
python3 scripts/build_dataset_catalogue.py   # spreadsheet  -> catalogue.json
python3 scripts/probe_endpoints.py           # catalogue    -> probe results + samples
python3 scripts/build_site_data.py           # all of it    -> site/catalogue.json
python3 scripts/generate_endpoint_docs.py    # all of it    -> docs/
python3 scripts/verify_catalogue.py          # reconcile catalogue against the spreadsheet
```

Run them in that order — each reads the previous one's output. `build_site_data`
also writes the resolved layer facts back into `catalogue.json`, which is how
`wcc_gis` knows offline which datasets are feature-queryable, which are raster,
and which need a layer picked.

## Tests

```bash
pip install pytest
pytest -m "not network"    # 231 offline tests, under a second
pytest                     # everything, ~2 minutes against live services
```

479 tests. See [`tests/README.md`](tests/README.md) — they exist because three
agents independently found 25 defects in the client, several of them silent
wrong answers, and these pin the fixed behaviour.

Found a better endpoint for something? Add it to `data/sources-supplementary.json`
and re-run the last three. Don't edit `catalogue.json`; it's generated.

---

## Publishing the explorer

Live at **https://claudecommunity-nz.github.io/wcc-emergency-gis-data/**

`site/` is static and deploys through `.github/workflows/pages.yml` on any push
that touches `site/`. The workflow enables Pages itself, so a fork works without
visiting Settings.

`site/catalogue.json` is generated — run `python3 scripts/build_site_data.py`
and commit the result before pushing, or the deployed page will lag the data.

Every council host sends permissive CORS headers, which is why the page can query
them directly with no proxy.

---

## Licence and attribution

The code here is MIT (see [LICENSE](LICENSE)). **The data is not ours.** Each
dataset belongs to its publisher — Wellington City Council, Greater Wellington
Regional Council, GNS Science, NIWA, Wellington Water, MBIE, NZTA, MetService.
Attribution and licence terms vary per dataset; several are CC BY 4.0, one is
CC BY-ND 4.0, and some are unstated. Check the dataset's page in
[`docs/`](docs/README.md) before publishing anything derived from it, and credit
the publisher.

Be considerate with request rates — these are council servers, and at least one
host starts throttling under concurrent load.
