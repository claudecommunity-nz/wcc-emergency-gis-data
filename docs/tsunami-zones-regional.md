# tsunami-zones-regional — Tsunami Evacuation Zones (Wellington Region, 2019)

_The spreadsheet calls this **Tsunami**. Source name was the bare word 'Tsunami'; red/orange/yellow zones per the description._

Tsunami Wellington Region Evacuation Zones 2019. Wellington region tsunami evacuation map containing three zones; red, orange and yellow, corresponding to different threat levels. Last updated 2019. The red zone, also known as the shore exclusion zone, can encompass wave heights with a 1% annual exceedance probability (i.e. 100 yr return period) from all sources (local, regional and distant). The orange zone was defined using probabilistic wave heights with a 0.2% AEP (i.e. 500 yr return period) from regional (1-3 hr travel time away) and distant sources (>3 hr travel time away). The yellow zone was defined using probabilistic wave heights with a 0.04% AEP (i.e. 2500 yr return period) from all possible sources and corresponds to the maximum credible event. Further information can be found in the report: Leonard, G.S., et al (2008), Tsunami Evacuation Zones for Wellington and Horizons Regions Defined by a GIS-Calculated Attenuation Rule. GNS Science Report 2008/30, 22pp. Mueller, C., Power, W.L. and Wang, X. (2015), Hydrodynamic Inundation Modelling and Delineation of Tsunami Evacuation Zones for Wellington Harbour. GNS Science Consultancy Report 2015/176, 30 p.

## Provenance

| | |
|---|---|
| Scope | regional (Greater Wellington Regional Council) |
| Theme | Earthquake Hazard data |
| Prepared for | GWRC |
| Prepared by | GNS Science |
| Year | 2019 |
| Coverage | Wellington Region |
| Source row | `81` of the WCC spreadsheet |

## Endpoint

```
https://mapping1.gw.govt.nz/arcgis/rest/services/GW/Emergencies_P/MapServer/23
```

- Status when probed: live
- Kind: `arcgis_rest`
- Verification: returned real layer metadata
- Native projection: EPSG:2193 (NZTM2000 — request `outSR=4326`)
- Geometry: `esriGeometryPolygon`
- Max records per request: `1000`
- Layer type: `Feature Layer`
- Features: `60`

## Use it

```python
import wcc_gis

wcc_gis.info('tsunami-zones-regional')                 # fields, geometry, limits
wcc_gis.count('tsunami-zones-regional')                # how many features
rows = wcc_gis.features('tsunami-zones-regional', limit=5)   # WGS84 lat/lng
gj   = wcc_gis.geojson('tsunami-zones-regional', bbox=wcc_gis.WELLINGTON)
```

Or straight HTTP:

```
https://mapping1.gw.govt.nz/arcgis/rest/services/GW/Emergencies_P/MapServer/23/query?where=1%3D1&outFields=*&outSR=4326&resultRecordCount=5&f=geojson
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

## Fields — 10

| Field | Type |
|---|---|
| `OBJECTID` | OID |
| `Zone_Class` | SmallInteger |
| `Col_Code` | String |
| `Evac_Zone` | String |
| `Location` | String |
| `Info` | String |
| `Heights` | String |
| `Shape` | Geometry |
| `Shape_Length` | Double |
| `Shape_Area` | Double |

## Example response

Trimmed from the saved sample ([`data/samples/tsunami-zones-regional.json`](../data/samples/tsunami-zones-regional.json)):

```json
{
  "id": 23,
  "name": "Tsunami",
  "type": "Feature Layer",
  "geometryType": "esriGeometryPolygon",
  "description": "Tsunami Wellington Region Evacuation Zones 2019. Wellington region tsunami evacuation map containing three zones; red, orange and yellow, corresponding to different threat levels. Last updated 2019.\nThe red zone, also known as the shore exclusion zone, can encompass wave heights with a 1% annual exc \u2026",
  "maxRecordCount": 1000,
  "currentVersion": 10.81,
  "copyrightText": "GWRC",
  "extent": {
    "xmin": 1735034.6568999998,
    "ymin": 5390523.5946,
    "xmax": 1876301.3357999995,
    "ymax": 5492396.3745,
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
      "name": "Zone_Class",
      "type": "esriFieldTypeSmallInteger"
    },
    {
      "name": "Col_Code",
      "type": "esriFieldTypeString"
    },
    {
      "name": "Evac_Zone",
      "type": "esriFieldTypeString"
    },
    {
      "name": "Location",
      "type": "esriFieldTypeString"
    },
    {
      "name": "Info",
      "type": "esriFieldTypeString"
    },
    "\u2026 4 more"
  ]
}
```

---

[← all datasets](README.md) · generated by `generate_endpoint_docs.py` — do not edit by hand
