# climate-soil-moisture-deficit — Climate projection: soil moisture deficit days (change in days per year)

_The spreadsheet calls this **Soil moisture deficit day**._

Soil moisture deficit days (changes in days per year)

## Provenance

| | |
|---|---|
| Scope | regional (Greater Wellington Regional Council) |
| Theme | Climate Data |
| Prepared for | GWRC |
| Prepared by | NIWA |
| Year | 2017 |
| Coverage | Wellington Region |
| Source row | `65` of the WCC spreadsheet |
| Inherited | prepared_for, year, prepared_by, coverage (blank in the sheet, taken from a sibling layer) |

## Endpoint

```
https://mapping1.gw.govt.nz/arcgis/rest/services/ClimateChange/Modelled_Climate_Change/MapServer/117
```

- Status when probed: live
- Kind: `arcgis_rest`
- Verification: returned real layer metadata
- Native projection: EPSG:2193 (NZTM2000 — request `outSR=4326`)
- **Raster layer — there are no features to query.** Ask the service to draw it instead (see below).

```
https://mapping1.gw.govt.nz/arcgis/rest/services/ClimateChange/Modelled_Climate_Change/MapServer/export?bbox=174.62,-41.36,174.94,-41.14&bboxSR=4326&imageSR=4326&size=760,470&layers=show:118&format=png32&transparent=true&f=image
```

## Child layers

This id is a **group layer** (or whole service) and cannot be queried directly — pick a child:

| layer= | Name |
|---:|---|
| `118` | Soil moisture deficit days changes by 2040 at RCP2.6 |
| `119` | Soil moisture deficit days changes by 2040 at RCP4.5 |
| `120` | Soil moisture deficit days changes by 2040 at RCP6.0 |
| `121` | Soil moisture deficit days changes by 2040 at RCP8.5 |
| `122` | Soil moisture deficit days changes by 2090 at RCP2.6 |
| `123` | Soil moisture deficit days changes by 2090 at RCP4.5 |
| `124` | Soil moisture deficit days changes by 2090 at RCP6.0 |
| `125` | Soil moisture deficit days changes by 2090 at RCP8.5 |

## Use it

```python
import wcc_gis

wcc_gis.sublayers('climate-soil-moisture-deficit')            # list the children
rows = wcc_gis.features('climate-soil-moisture-deficit', layer=118, limit=5)
```

Or straight HTTP:

```
https://mapping1.gw.govt.nz/arcgis/rest/services/ClimateChange/Modelled_Climate_Change/MapServer/117/query?where=1%3D1&outFields=*&outSR=4326&resultRecordCount=5&f=geojson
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

Trimmed from the saved sample ([`data/samples/climate-soil-moisture-deficit.json`](../data/samples/climate-soil-moisture-deficit.json)):

```json
{
  "id": 117,
  "name": "Soil moisture deficit days (changes in days per year)",
  "type": "Group Layer",
  "description": "Projected changes in the number of days per year of soil moisture deficit (accumulation over the July-June \u2018hydrologic year\u2019) for the Wellington Region. Fig 5-9. p.138",
  "currentVersion": 10.81,
  "copyrightText": "NIWA",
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
      "id": 118,
      "name": "Soil moisture deficit days changes by 2040 at RCP2.6"
    },
    {
      "id": 119,
      "name": "Soil moisture deficit days changes by 2040 at RCP4.5"
    },
    {
      "id": 120,
      "name": "Soil moisture deficit days changes by 2040 at RCP6.0"
    },
    {
      "id": 121,
      "name": "Soil moisture deficit days changes by 2040 at RCP8.5"
    },
    {
      "id": 122,
      "name": "Soil moisture deficit days changes by 2090 at RCP2.6"
    },
    {
      "id": 123,
      "name": "Soil moisture deficit days changes by 2090 at RCP4.5"
    },
    {
      "id": 124,
      "name": "Soil moisture deficit days changes by 2090 at RCP6.0"
    },
    {
      "id": 125,
      "name": "Soil moisture deficit days changes by 2090 at RCP8.5"
    }
  ]
}
```

---

[← all datasets](README.md) · generated by `generate_endpoint_docs.py` — do not edit by hand
