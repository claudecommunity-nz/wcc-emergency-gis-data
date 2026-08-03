# flood-depths — Wellington City Modelled Flood Depths

_The spreadsheet calls this **Wellington City Flood Zones**. Source name 'Flood Zones' understates it: the service publishes per-catchment flood depth rasters. Deliberately not naming a return period - the service is WCC100yrCC2025 but the sheet's description says 1yr ARI, and I could not resolve which is right._

Wellington City Council and Wellington Water are working together to create an updated flood hazard map for Wellington catchments.Combined stormwater flooding results for WCC for a 1yrARI even-t including climate change. Includes the following catchments: Owhiro Bay, Horokiwi, Haitaitai & Kilbirnie, Karori, Roseneath, Island Bay, Lyall Bay, Southern CBD, Tawa, Johnsonville, Khandallah, &Miramar, Wilton. The main purpose of a flood hazard map is to provide up-to-date information to the community. It takes into account sea level rise and increased rainfall caused by climate change and will help people better prepare for existing flood risks and avoid inappropriate building in floodplains. The flood hazard map gives you the opportunity to see what your suburb would look like in a once in 10 year flood and a once in 50-100 year flood.

## Provenance

| | |
|---|---|
| Scope | wcc (Wellington City Council) |
| Theme | Flood data |
| Prepared for | WCC and WW |
| Prepared by | WW / WCC - Jacobs |
| Year | updated 2021 |
| Coverage | Wellington City |
| Source row | `16` of the WCC spreadsheet |

## Endpoint

```
https://gis.wellingtonwater.co.nz/server1/rest/services/Modelling/WCC100yrCC2025FloodDepths_FB/MapServer
```

- Status when probed: live
- Kind: `arcgis_rest`
- Verification: returned real layer metadata
- Max records per request: `2000`

## Child layers

This id is a **group layer** (or whole service) and cannot be queried directly — pick a child:

| layer= | Name |
|---:|---|
| `15` | WCC100yrCC2025FloodDepths_Tawa_FB |
| `14` | WCC100yrCC2025FloodDepths_SouthernCBD_FB |
| `13` | WCC100yrCC2025FloodDepths_Roseneath_FB |
| `12` | WCC100yrCC2025FloodDepths_OwhiroBay_FB |
| `11` | WCC100yrCC2025FloodDepths_Ngaio_FB |
| `10` | WCC100yrCC2025FloodDepths_NCBD_FB |
| `9` | WCC100yrCC2025FloodDepths_Miramar_FB |
| `8` | WCC100yrCC2025FloodDepths_LyallHoughton_FB |
| `7` | WCC100yrCC2025FloodDepths_Karori_FB |
| `6` | WCC100yrCC2025FloodDepths_Johnsonville_FB |
| `5` | WCC100yrCC2025FloodDepths_IslandBay_FB |
| `4` | WCC100yrCC2025FloodDepths_Horokiwi_FB |
| `3` | WCC100yrCC2025FloodDepths_HataitaiKilbirnie_FB |
| `2` | WCC100yrCC2025FloodDepths_ChurtonPark_FB |
| `0` | WCC100yrCC2025FloodDepths_Wilton_FB |
| `1` | WCC100yrCC2025FloodDepths_Khandallah_FB |

## Use it

```python
import wcc_gis

wcc_gis.info('flood-depths')                 # fields, geometry, limits
wcc_gis.count('flood-depths')                # how many features
rows = wcc_gis.features('flood-depths', limit=5)   # WGS84 lat/lng
gj   = wcc_gis.geojson('flood-depths', bbox=wcc_gis.WELLINGTON)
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
| `Shape` | Geometry |
| `Depth` | Double |
| `DepthText` | String |
| `Flood_Info` | String |
| `url` | String |
| `Shape_Length` | Double |
| `Shape_Area` | Double |

## Example response

Trimmed from the saved sample ([`data/samples/flood-depths.json`](../data/samples/flood-depths.json)):

```json
{
  "description": "<DIV STYLE=\"text-align:Left;font-size:12pt\"><DIV><DIV><P><SPAN><SPAN>Combined stormwater flooding results for WCC for a 100yrARI event including climate change and freeboard. </SPAN></SPAN></P><P><SPAN><SPAN>Purpose:</SPAN></SPAN></P><P><SPAN><SPAN>Wellington City Council and Wellington Water are wo \u2026",
  "maxRecordCount": 2000,
  "currentVersion": 11.3,
  "copyrightText": "Wellington Water Ltd Modelling Team",
  "layers": [
    {
      "id": 15,
      "name": "WCC100yrCC2025FloodDepths_Tawa_FB"
    },
    {
      "id": 14,
      "name": "WCC100yrCC2025FloodDepths_SouthernCBD_FB"
    },
    {
      "id": 13,
      "name": "WCC100yrCC2025FloodDepths_Roseneath_FB"
    },
    {
      "id": 12,
      "name": "WCC100yrCC2025FloodDepths_OwhiroBay_FB"
    },
    {
      "id": 11,
      "name": "WCC100yrCC2025FloodDepths_Ngaio_FB"
    },
    {
      "id": 10,
      "name": "WCC100yrCC2025FloodDepths_NCBD_FB"
    },
    {
      "id": 9,
      "name": "WCC100yrCC2025FloodDepths_Miramar_FB"
    },
    {
      "id": 8,
      "name": "WCC100yrCC2025FloodDepths_LyallHoughton_FB"
    },
    {
      "id": 7,
      "name": "WCC100yrCC2025FloodDepths_Karori_FB"
    },
    {
      "id": 6,
      "name": "WCC100yrCC2025FloodDepths_Johnsonville_FB"
    },
    {
      "id": 5,
      "name": "WCC100yrCC2025FloodDepths_IslandBay_FB"
    },
    {
      "id": 4,
      "name": "WCC100yrCC2025FloodDepths_Horokiwi_FB"
    }
  ]
}
```

---

[← all datasets](README.md) · generated by `generate_endpoint_docs.py` — do not edit by hand
