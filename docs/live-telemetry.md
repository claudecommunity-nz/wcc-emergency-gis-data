# Live telemetry — river level, flow and rainfall

**Not in the WCC spreadsheet**, but the only genuinely real-time regional feed and
probably the most useful thing here for a live emergency picture: Greater
Wellington's Hilltop server, 5-minute observations, current to the minute.

```
https://hilltop.gw.govt.nz/Telemetry.hts
```

- No key, no auth, no rate limit encountered.
- **3,339 sites, 2,787 with coordinates — already WGS84.** No reprojection.
- Responses are Hilltop XML, not JSON.

## Use it

```python
import wcc_gis

sites = wcc_gis.hilltop_sites()            # [{'site': ..., 'lat': ..., 'lng': ...}]
wcc_gis.hilltop_measurements("Hutt River at Taita Gorge")
# ['Stage', 'Flow', '7-day moving mean flow', 'Daily mean flow', ...]

readings = wcc_gis.hilltop_data("Hutt River at Taita Gorge", "Stage", "PT6H")
readings[-1]        # {'time': '2026-08-03T20:40:00', 'value': 24613.0}
wcc_gis.hilltop_units("Hutt River at Taita Gorge", "Stage")     # 'mm'
wcc_gis.hilltop_units("Hutt River at Taita Gorge", "Flow")      # 'm³/sec'
```

## Requests

| Request | URL |
|---|---|
| Sites with coordinates | `?service=Hilltop&request=SiteList&location=LatLong` |
| Measurements at a site | `?service=Hilltop&request=MeasurementList&Site=<site>` |
| Observations | `?service=Hilltop&request=GetData&Site=<site>&Measurement=Stage&TimeInterval=PT6H` |

`TimeInterval` is an ISO 8601 duration: `PT6H`, `P1D`, `P7D`. Or use `From=` /
`To=` with ISO timestamps.

Common measurements: `Stage` (river height), `Flow`, `Rainfall`, plus derived
daily means. Ask per site — not every gauge records everything.

## Gotchas

**Spaces must be `%20`, not `+`.** A `+` is not decoded server-side and you get
`<Error>No data for site Hutt+River+at+Taita+Gorge</Error>` with HTTP 200. This
is the single most likely thing to cost you twenty minutes. `wcc_gis` handles it;
if you roll your own, use `urllib.parse.quote(name, safe='')`.

**Units are not what you might guess, and they differ per measurement.** Verified
against the server's own `<Units>` element: **flow is m³/sec**, **stage is mm**
(a reading of `24613` is 24.6 m), **rainfall is mm**. Call
`wcc_gis.hilltop_units(site, measurement)` rather than assuming — labelling flow
as l/s is wrong by a factor of a thousand.

**Errors arrive as HTTP 200** with an `<Error>` element in the body. Check for it.

## Example response

```xml
<Hilltop>
  <Measurement SiteName="Hutt River at Taita Gorge">
    <DataSource Name="Stage" NumItems="1"/>
    <Data DateFormat="Calendar" NumItems="1">
      <E><T>2026-08-03T20:35:00</T><I1>24614</I1></E>
      <E><T>2026-08-03T20:40:00</T><I1>24613</I1></E>
    </Data>
  </Measurement>
</Hilltop>
```

## Joining gauges to the map

The GW viewers load two ArcGIS services the spreadsheet never mentions, and their
`Name` field matches Hilltop site names **exactly** (47/47 flow sites, 2/2
reporting rain sites). So ArcGIS gives you the pin, Hilltop gives you the value:

```python
import wcc_gis

for site in wcc_gis.features("river-levels-viewer", out_fields=["Name"]):
    readings = wcc_gis.hilltop_data(site["Name"], "Flow", "PT1H")
    if readings:
        print(site["Name"], site["lat"], site["lng"], readings[-1]["value"])
```

| Dataset | Service | Layers |
|---|---|---|
| [`river-levels-viewer`](river-levels-viewer.md) | `GW/River_flows_P_2023/MapServer` | `0` Gauged Flow Sites, `1` Rivers, `2` Streams |
| [`rainfall-observations`](rainfall-observations.md) | `Rainfall/MapServer` | `0` no rain in 6h, `1` latest readings, `2` last-6h total |

Both are on `mapping.gw.govt.nz` — note that host, not `mapping1`. Layer `1` of
the rainfall service is time-filtered and usually returns nothing; layer `2` is
the one with sites currently reporting.

**Coordinates verified.** Checked against two independent sources: Hilltop's own
published lat/long for the same sites (median disagreement **0.4 m**, 46 of 47
within 10 m) and an independent reprojection of the layers' raw NZTM
`Easting`/`Northing` via Esri's GeometryServer (max **0.59 m**). One outlier —
*Waikanae River at Water Treatment Plant* differs by **228 m** between ArcGIS and
Hilltop. Everything else agrees within 10 m, so treat that one gauge's position
as approximate and prefer the Hilltop coordinate.

## Other live feeds in the catalogue

These three are marked `Live` in the spreadsheet and are all ArcGIS FeatureServers:

| id | Feed |
|---|---|
| [`metservice-warnings`](metservice-warnings.md) | MetService weather warnings (CAP), via Eagle Technologies |
| [`nzta-warnings`](nzta-warnings.md) | NZTA highway warnings — `layer=0` Road Events, `layer=1` Road Area Events |
| [`shaking-layers`](shaking-layers.md) | GNS ShakingLayers — ground motion from seismic events |

---

[← all datasets](README.md)
