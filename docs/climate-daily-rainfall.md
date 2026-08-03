# climate-daily-rainfall — Climate projection: daily rainfall, 99th percentile (% change)

_The spreadsheet calls this **Daily rainfall**._

Daily rainfall - (change in 99th percentile, in %)

## Provenance

| | |
|---|---|
| Scope | regional (Greater Wellington Regional Council) |
| Theme | Climate Data |
| Prepared for | GWRC |
| Prepared by | NIWA |
| Year | 2017 |
| Coverage | Wellington Region |
| Source row | `70` of the WCC spreadsheet |
| Inherited | prepared_for, year, prepared_by, coverage (blank in the sheet, taken from a sibling layer) |

## Endpoint

```
https://mapping1.gw.govt.nz/arcgis/rest/services/ClimateChange/Modelled_Climate_Change/MapServer/54
```

- Status when probed: live
- Kind: `arcgis_rest`
- Verification: returned real layer metadata
- Native projection: EPSG:2193 (NZTM2000 — request `outSR=4326`)
- **Raster layer — there are no features to query.** Ask the service to draw it instead (see below).

```
https://mapping1.gw.govt.nz/arcgis/rest/services/ClimateChange/Modelled_Climate_Change/MapServer/export?bbox=174.62,-41.36,174.94,-41.14&bboxSR=4326&imageSR=4326&size=760,470&layers=show:55&format=png32&transparent=true&f=image
```

## Child layers

This id is a **group layer** (or whole service) and cannot be queried directly — pick a child:

| layer= | Name |
|---:|---|
| `55` | Daily rainfall - 99th percentile change % by 2040 at RCP2.6 |
| `56` | Daily rainfall - 99th percentile change % by 2040 at RCP4.5 |
| `57` | Daily rainfall - 99th percentile change % by 2040 at RCP6.0 |
| `58` | Daily rainfall - 99th percentile change % by 2040 at RCP8.5 |
| `59` | Daily rainfall - 99th percentile change % by 2090 at RCP2.6 |
| `60` | Daily rainfall - 99th percentile change % by 2090 at RCP4.5 |
| `61` | Daily rainfall - 99th percentile change % by 2090 at RCP6.0 |
| `62` | Daily rainfall - 99th percentile change % by 2090 at RCP8.5 |

## Use it

```python
import wcc_gis

wcc_gis.sublayers('climate-daily-rainfall')            # list the children
rows = wcc_gis.features('climate-daily-rainfall', layer=55, limit=5)
```

Or straight HTTP:

```
https://mapping1.gw.govt.nz/arcgis/rest/services/ClimateChange/Modelled_Climate_Change/MapServer/54/query?where=1%3D1&outFields=*&outSR=4326&resultRecordCount=5&f=geojson
```

### Supported query parameters

| Parameter | What it does | Default |
|---|---|---|
| `where` | SQL filter on attributes, e.g. `Zone_Class = 1`. Default `1=1` (everything). | `1=1` |
| `outFields` | Comma-separated field names, or `*` for all. | `*` |
| `outSR` | **Output spatial reference. Always send `4326`** or you get NZTM metres. | layer's own (2193) |
| `f` | Response format: `geojson`, `json`, `html`, `pjson`. | `html` |
| `geometry` | Spatial filter, e.g. `west,south,east,north` with an envelope. | none |
| `geometryType` | Shape of `geometry`, usually `esriGeometryEnvelope`. | none |
| `inSR` | Spatial reference of your `geometry` - send `4326` if you pass WGS84. | layer's own |
| `spatialRel` | How to compare, usually `esriSpatialRelIntersects`. | `esriSpatialRelIntersects` |
| `resultRecordCount` | Page size. Capped by the layer's `maxRecordCount`. | layer maximum |
| `resultOffset` | Skip this many records - use with `resultRecordCount` to page. | `0` |
| `returnCountOnly` | `true` returns just `{"count": N}` - cheap, ask before pulling. | `false` |
| `returnGeometry` | `false` drops geometry when you only need attributes. | `true` |
| `orderByFields` | Sort, e.g. `OBJECTID DESC`. | unordered |

## Example response

Trimmed from the saved sample ([`data/samples/climate-daily-rainfall.json`](../data/samples/climate-daily-rainfall.json)):

```json
{
  "id": 54,
  "name": "Daily rainfall - (change in 99th percentile, in %)",
  "type": "Group Layer",
  "description": "Change in the magnitude of the 99th percentile of daily precipitation (in %), at 2040 and 2090. \nProjected change in 99th percentile of daily precipitation is relative to 1986-2005.\nFig 4-37, p.102",
  "currentVersion": 10.81,
  "copyrightText": "NIWA,GWRC",
  "extent": {
    "xmin": 1728970.0949979508,
    "ymin": 5378199.463365944,
    "xmax": 1879862.3540181334,
    "ymax": 5521150.024542959,
    "spatialReference": {
      "wkid": 2193,
      "latestWkid": 2193
    }
  },
  "subLayers": [
    {
      "id": 55,
      "name": "Daily rainfall - 99th percentile change % by 2040 at RCP2.6"
    },
    {
      "id": 56,
      "name": "Daily rainfall - 99th percentile change % by 2040 at RCP4.5"
    },
    {
      "id": 57,
      "name": "Daily rainfall - 99th percentile change % by 2040 at RCP6.0"
    },
    {
      "id": 58,
      "name": "Daily rainfall - 99th percentile change % by 2040 at RCP8.5"
    },
    {
      "id": 59,
      "name": "Daily rainfall - 99th percentile change % by 2090 at RCP2.6"
    },
    {
      "id": 60,
      "name": "Daily rainfall - 99th percentile change % by 2090 at RCP4.5"
    },
    {
      "id": 61,
      "name": "Daily rainfall - 99th percentile change % by 2090 at RCP6.0"
    },
    {
      "id": 62,
      "name": "Daily rainfall - 99th percentile change % by 2090 at RCP8.5"
    }
  ]
}
```

---

[← all datasets](README.md) · generated by `generate_endpoint_docs.py` — do not edit by hand
