# landslide-process — Landslide Morphology: Geomorphic Process (GNS SLIDE)

_The spreadsheet calls this **SLIDE Morphological Data - Genesis**. Source called this 'Genesis'; description says it describes the type of geomorphological process._

This dataset comprises polygons with attributes describing the type of the geomorphological process. It was derived using information in the Morphology and InterpretedMaterials datasets.The processes were grouped based on their dominant origin (anthropogenic, coastal or mass movement). For anthropogenic processes such as cut slopes, fill bodies and landfills, the approximate time of the modification was estimated from the dates of the available aerial imagery that was captured before and after the modification occurred.

## Provenance

| | |
|---|---|
| Scope | wcc (Wellington City Council) |
| Theme | Landslides |
| Prepared for | WCC/MBIE |
| Prepared by | GNS Science |
| Year | — |
| Coverage | Wellington City |
| Source row | `19` of the WCC spreadsheet |
| Inherited | prepared_for, prepared_by, coverage (blank in the sheet, taken from a sibling layer) |

## Endpoint

```
https://gis.wcc.govt.nz/arcgis/rest/services/Environment/GNSSLIDEMorphologicalData/MapServer/2
```

- Status when probed: live
- Kind: `arcgis_rest`
- Verification: returned real layer metadata
- Native projection: EPSG:2193 (NZTM2000 — request `outSR=4326`)
- Geometry: `esriGeometryPolygon`
- Max records per request: `2000`
- Layer type: `Feature Layer`
- Features: `6401`

## Use it

```python
import wcc_gis

wcc_gis.info('landslide-process')                 # fields, geometry, limits
wcc_gis.count('landslide-process')                # how many features
rows = wcc_gis.features('landslide-process', limit=5)   # WGS84 lat/lng
gj   = wcc_gis.geojson('landslide-process', bbox=wcc_gis.WELLINGTON)
```

Or straight HTTP:

```
https://gis.wcc.govt.nz/arcgis/rest/services/Environment/GNSSLIDEMorphologicalData/MapServer/2/query?where=1%3D1&outFields=*&outSR=4326&resultRecordCount=5&f=geojson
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

## Fields — 8

| Field | Type |
|---|---|
| `OBJECTID` | OID |
| `Type` | String |
| `Subtype` | String |
| `GenesisGroup` | String |
| `DateOrigin` | String |
| `SHAPE` | Geometry |
| `SHAPE.STArea()` | Double |
| `SHAPE.STLength()` | Double |

## Example response

Trimmed from the saved sample ([`data/samples/landslide-process.json`](../data/samples/landslide-process.json)):

```json
{
  "id": 2,
  "name": "Genesis",
  "type": "Feature Layer",
  "geometryType": "esriGeometryPolygon",
  "description": "This dataset comprises polygons with attributes describing the type of the geomorphological process. It was derived using information in the Morphology and InterpretedMaterials datasets.The processes were grouped based on their dominant origin (anthropogenic, coastal or mass movement). For anthropog \u2026",
  "maxRecordCount": 2000,
  "currentVersion": 10.91,
  "copyrightText": "GNS Science",
  "extent": {
    "xmin": 1742453.5817,
    "ymin": 5420997.2107,
    "xmax": 1755338.1605000002,
    "ymax": 5438850.7483,
    "spatialReference": {
      "wkid": 2193,
      "latestWkid": 2193,
      "xyTolerance": 0.001,
      "zTolerance": 2,
      "mTolerance": 0.001,
      "falseX": -4020900,
      "falseY": 1900,
      "xyUnits": 450445547.3910538,
      "falseZ": 0,
      "zUnits": 1,
      "falseM": -100000,
      "mUnits": 10000
    }
  },
  "fields": [
    {
      "name": "OBJECTID",
      "type": "esriFieldTypeOID"
    },
    {
      "name": "Type",
      "type": "esriFieldTypeString"
    },
    {
      "name": "Subtype",
      "type": "esriFieldTypeString"
    },
    {
      "name": "GenesisGroup",
      "type": "esriFieldTypeString"
    },
    {
      "name": "DateOrigin",
      "type": "esriFieldTypeString"
    },
    {
      "name": "SHAPE",
      "type": "esriFieldTypeGeometry"
    },
    "\u2026 2 more"
  ]
}
```

---

[← all datasets](README.md) · generated by `generate_endpoint_docs.py` — do not edit by hand
