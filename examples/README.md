# Examples

Eight runnable scripts, simple to sophisticated. Every one of them talks to the
real council services — no keys, no setup, nothing to install.

```bash
python3 examples/01_browse_the_catalogue.py
```

| | Script | What it teaches |
|---|---|---|
| 01 | [`browse_the_catalogue`](01_browse_the_catalogue.py) | Find a dataset id. Offline — the catalogue is a local file. |
| 02 | [`your_first_query`](02_your_first_query.py) | `info` → `count` → `features`. Fields, limits, a `where` clause. |
| 03 | [`geojson_for_a_map`](03_geojson_for_a_map.py) | GeoJSON out, clipped to a bounding box, saved to disk. |
| 04 | [`raster_layers`](04_raster_layers.py) | A quarter of the catalogue has no features — render it as an image. |
| 05 | [`live_river_gauges`](05_live_river_gauges.py) | Hilltop telemetry, and reading units off the server instead of guessing. |
| 06 | [`join_gauges_to_the_map`](06_join_gauges_to_the_map.py) | Join two systems on site name: locations from ArcGIS, values from Hilltop. |
| 07 | [`whats_the_hazard_here`](07_whats_the_hazard_here.py) | Point-in-polygon, using `extra=` to pass ArcGIS parameters straight through. |
| 08 | [`situation_report`](08_situation_report.py) | Four sources combined into one readable brief. Roughly a module's shape. |

`08` takes arguments:

```bash
python3 examples/08_situation_report.py -41.2924 174.7787 "Te Aro"
```

Scripts 03 and 04 write into `examples/out/`, which is gitignored.

## Things these examples deliberately show

- **Always ask for WGS84.** The services publish NZTM2000 (metres). `wcc_gis`
  sends `outSR=4326` on every request so your coordinates plot.
- **Check what kind of layer it is.** Feature layers answer queries; raster
  layers only draw. `04` shows the error you get and what to do instead.
- **Never assume units.** Hilltop flow is m³/sec and stage is mm — off by a
  thousand if you guess. `05` reads them from the server.
- **A response is not a current response.** Retired gauges cheerfully return
  readings from 1994. `08` checks the timestamp before trusting one.
