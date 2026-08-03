# liquefaction-regional — Earthquake Liquefaction Potential (Regional)

_The spreadsheet calls this **Liquefaction**. Source name was the bare word 'Liquefaction'._

Earthquake Liquefaction Potential. Liquefaction risk for the Wellington region based on pre-existing datasets, GNS, 2018. Liquefaction risk is related to the type of soils present. This data shows the locations of soils that have a significant risk of liquefaction occurring, and the level of that risk for the entire region. This data is based on exisitng geological maps published by GNS and similar investigations. This limits the usable scales of the data to between 1:50,000 and 1:250,000. Use at larger scales requires more detailed investigations first. This data is best used in conjunction with the report from GNS referred to below. It is available to download from the GNS website at https://shop.gns.cri.nz/sr_2014-016-pdf/. Dellow, G.D.; Perrin, N.D.; Ries, W.F. 2018 Liquefaction hazard in the Wellington region. Lower Hutt, N.Z.: GNS Science. GNS Science report 2014/16. 71 p.; doi:10.21420/G28S8J

## Provenance

| | |
|---|---|
| Scope | regional (Greater Wellington Regional Council) |
| Theme | Earthquake Hazard data |
| Prepared for | GWRC |
| Prepared by | GNS Science |
| Year | — |
| Coverage | Wellington Region |
| Source row | `80` of the WCC spreadsheet |

## Endpoint

```
https://mapping1.gw.govt.nz/arcgis/rest/services/GW/Emergencies_P/MapServer/10
```

- Status when probed: live
- Kind: `arcgis_rest`
- Verification: returned real layer metadata
- Native projection: EPSG:2193 (NZTM2000 — request `outSR=4326`)
- Geometry: `esriGeometryPolygon`
- Max records per request: `1000`
- Layer type: `Feature Layer`
- Features: `502`

## Use it

```python
import wcc_gis

wcc_gis.info('liquefaction-regional')                 # fields, geometry, limits
wcc_gis.count('liquefaction-regional')                # how many features
rows = wcc_gis.features('liquefaction-regional', limit=5)   # WGS84 lat/lng
gj   = wcc_gis.geojson('liquefaction-regional', bbox=wcc_gis.WELLINGTON)
```

Or straight HTTP:

```
https://mapping1.gw.govt.nz/arcgis/rest/services/GW/Emergencies_P/MapServer/10/query?where=1%3D1&outFields=*&outSR=4326&resultRecordCount=5&f=geojson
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

## Fields — 7

| Field | Type |
|---|---|
| `OBJECTID` | OID |
| `Shape` | Geometry |
| `Source` | String |
| `Liquefaction` | String |
| `Simplified` | String |
| `Shape_Length` | Double |
| `Shape_Area` | Double |

## Example response

Trimmed from the saved sample ([`data/samples/liquefaction-regional.json`](../data/samples/liquefaction-regional.json)):

```json
{
  "id": 10,
  "name": "Liquefaction",
  "type": "Feature Layer",
  "geometryType": "esriGeometryPolygon",
  "description": "Earthquake Liquefaction Potential. Liquefaction risk for the Wellington region based on pre-existing datasets, GNS, 2018.\nLiquefaction risk is related to the type of soils present. This data shows the locations of soils that have a significant risk of liquefaction occurring, and the level of that ri \u2026",
  "maxRecordCount": 1000,
  "currentVersion": 10.81,
  "copyrightText": "GWRC",
  "extent": {
    "xmin": 1736194.1475999998,
    "ymin": 5390824.6616,
    "xmax": 1876225.5467999997,
    "ymax": 5492359.9439,
    "spatialReference": {
      "wkid": 2193,
      "latestWkid": 2193
    }
  },
  "fields": [
    {
      "name": "OBJECTID",
      "type": "esriFieldTypeOID"
    },
    {
      "name": "Shape",
      "type": "esriFieldTypeGeometry"
    },
    {
      "name": "Source",
      "type": "esriFieldTypeString"
    },
    {
      "name": "Liquefaction",
      "type": "esriFieldTypeString"
    },
    {
      "name": "Simplified",
      "type": "esriFieldTypeString"
    },
    {
      "name": "Shape_Length",
      "type": "esriFieldTypeDouble"
    },
    "\u2026 1 more"
  ]
}
```

---

[← all datasets](README.md) · generated by `generate_endpoint_docs.py` — do not edit by hand
