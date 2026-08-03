# parks-tracks — Parks Tracks

Walking, Cycling, Other. Tracks around the city.

## Provenance

| | |
|---|---|
| Scope | wcc (Wellington City Council) |
| Theme | Other useful data |
| Prepared for | WCC |
| Prepared by | — |
| Year | — |
| Coverage | Wellington City |
| Source row | `36` of the WCC spreadsheet |

## Endpoint

```
https://gis.wcc.govt.nz/arcgis/rest/services/Parks/WCC_Tracks/MapServer/0
```

- Status when probed: live
- Kind: `arcgis_rest`
- Verification: returned real layer metadata
- Native projection: EPSG:2193 (NZTM2000 — request `outSR=4326`)
- Geometry: `esriGeometryPolyline`
- Max records per request: `2000`
- Layer type: `Feature Layer`
- Features: `1593`

## Use it

```python
import wcc_gis

wcc_gis.info('parks-tracks')                 # fields, geometry, limits
wcc_gis.count('parks-tracks')                # how many features
rows = wcc_gis.features('parks-tracks', limit=5)   # WGS84 lat/lng
gj   = wcc_gis.geojson('parks-tracks', bbox=wcc_gis.WELLINGTON)
```

Or straight HTTP:

```
https://gis.wcc.govt.nz/arcgis/rest/services/Parks/WCC_Tracks/MapServer/0/query?where=1%3D1&outFields=*&outSR=4326&resultRecordCount=5&f=geojson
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

## Fields — 35

| Field | Type |
|---|---|
| `OBJECTID` | OID |
| `area_name` | String |
| `name_1` | String |
| `name_2` | String |
| `comments` | String |
| `maintain` | String |
| `MaintainBy` | String |
| `Walk_Class` | String |
| `MTB_Class` | String |
| `MTB_Track_Type` | String |
| `MTB_Track_Dir` | String |
| `Horse_Permitted` | String |
| `MTB_Track_Style` | String |
| `walking_only` | String |
| `Regional_Classification` | String |
| `mgmt_plan` | String |
| `GlobalID` | GUID |
| `Primary_Use` | String |
| `Accessway` | String |
| `Road_Section` | String |
| `GlobalID_1` | GlobalID |
| `Shape` | Geometry |
| `Spray_Sort` | Date |
| `Task` | String |
| `New_Track_Date` | Date |
| `Name_3` | String |
| `named_walkway` | String |
| `MB_Area_Name` | String |
| `cut_date` | Date |
| `spray_date` | Date |
| `operational_name` | String |
| `sorting` | Double |
| `Run` | String |
| `GUID` | GUID |
| `Shape.STLength()` | Double |

## Example response

Trimmed from the saved sample ([`data/samples/parks-tracks.json`](../data/samples/parks-tracks.json)):

```json
{
  "id": 0,
  "name": "Parks Track",
  "type": "Feature Layer",
  "geometryType": "esriGeometryPolyline",
  "description": "Track Maintenance requirements of the WCC Track Network. Contains Maintain By data field to indicate the primary responsibility for maintenance requirements. e.g. Track Maintenance Team, Community Group, Botanic Gardens Team, Otari Team, Horticultural Team, Mowing Team, Private Land, Roading Maintai \u2026",
  "maxRecordCount": 2000,
  "currentVersion": 10.91,
  "copyrightText": "PSR GIS Team - data, PSR Operational Projects Team - attributes.",
  "extent": {
    "xmin": 1740412.9075999996,
    "ymin": 5419632.3733,
    "xmax": 1758549.6157,
    "ymax": 5443547.0891,
    "spatialReference": {
      "wkid": 2193,
      "latestWkid": 2193,
      "xyTolerance": 0.001,
      "zTolerance": 0.001,
      "mTolerance": 0.001,
      "falseX": -4020900,
      "falseY": 1900,
      "xyUnits": 450445547.3910538,
      "falseZ": -100000,
      "zUnits": 10000,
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
      "name": "area_name",
      "type": "esriFieldTypeString"
    },
    {
      "name": "name_1",
      "type": "esriFieldTypeString"
    },
    {
      "name": "name_2",
      "type": "esriFieldTypeString"
    },
    {
      "name": "comments",
      "type": "esriFieldTypeString"
    },
    {
      "name": "maintain",
      "type": "esriFieldTypeString"
    },
    "\u2026 29 more"
  ]
}
```

---

[← all datasets](README.md) · generated by `generate_endpoint_docs.py` — do not edit by hand
