# Additional sources

**A second list, separate from the key datasets in this catalogue.** It comes
from a five-domain research sweep (hazards, weather & ocean, lifelines,
population, emergency management) run for the hackathon. Every endpoint below
was hit and verified returning real data on **2026-08-04** unless marked
otherwise. Services change — re-verify before relying on one.

The strongest finds also have structured entries in
[`data/sources-supplementary.json`](../data/sources-supplementary.json) under
`extra`. This page is the full picture, including key-gated sources, dead ends
and the traps that will cost you an hour.

> Hazard-planning and monitoring feeds, not live emergency information.
> **In an emergency call 111.**

## Start here

Four things worth knowing before anything else:

1. **WCC published an official hackathon bundle.** 24 layers on one service —
   `EM_Hackathon_WCC_Layers/FeatureServer` on
   `services1.arcgis.com/CPYspmTk3abe6d7i` — plus a `GW_Layers` companion with 6
   GWRC hazard layers. Largely overlaps this catalogue, but it is the
   officially-blessed stack in one call.
2. **NEMA runs open ArcGIS feeds** (org `services5.arcgis.com/cJn6oR1QqErYBL5d`,
   no auth): the Emergency Mobile Alert broadcast polygons, national electricity
   outages across 18 lines companies, CDEM group boundaries, and national
   tsunami-evacuation vector tiles.
3. **A complete demo needs zero signups.** EMA alert polygons + national power
   outages + community emergency hubs + CDEM boundaries answers: *"an alert was
   broadcast over this area — which hubs are inside it, do they have power, and
   which CDEM group owns the response?"*
4. **Two data gaps worth naming in a pitch**: no public marae dataset, and no
   aged-care/retirement-village dataset — the most vulnerable populations have
   the worst data.

## Alerts & emergency management

| Source | Notes | Endpoint |
|---|---|---|
| NEMA Emergency Mobile Alert history | 108 records, live + historic (filter on `historic`). The actual cell-broadcast polygons. | [endpoint](https://services5.arcgis.com/cJn6oR1QqErYBL5d/arcgis/rest/services/NZ_CAP_Alerts_%28Read_only%29/FeatureServer/0) |
| NEMA national electricity outages | 18 distributors incl. Wellington Electricity; customer counts; near-real-time. | [endpoint](https://services5.arcgis.com/cJn6oR1QqErYBL5d/arcgis/rest/services/electricity_outages_read_only/FeatureServer/0) |
| NEMA CDEM group boundaries | Which CDEM group is responsible at any point. | [endpoint](https://services5.arcgis.com/cJn6oR1QqErYBL5d/arcgis/rest/services/CDEM_Group_Boundaries/FeatureServer/0) |
| NEMA national tsunami evacuation zones | National vector tiles, republished 2026-05. Complements the region-only layer here. | [endpoint](https://tiles.arcgis.com/tiles/cJn6oR1QqErYBL5d/arcgis/rest/services/aotearoa_nz_tsunami_evacuation_zones/VectorTileServer) |
| Community Emergency Hubs (GWRC/WREMO) | 126 hubs. Layers 1–6 of the same service: ambulance, fire, hospitals, medical centres, police. **CC BY-NC-ND 4.0.** Paginate. | [endpoint](https://mapping.gw.govt.nz/arcgis/rest/services/GW/Emergencies_P/MapServer/2) |
| Hubs with activation-guide links | Upper Hutt copy, 127 hubs. ⚠️ The per-hub `Link` PDFs now **404** — WREMO consolidated them into one regional hub guide (July 2025); treat `Link` as a naming key only. | [endpoint](https://services1.arcgis.com/H0o1MSouS8mlA3T1/arcgis/rest/services/Community_Emergency_Hubs_in_Wellington/FeatureServer/0) · [regional guide](https://www.wremo.nz/assets/Hub-Guides/Regional-Hub-Guide-2025/Wellington-Region-Hub-Guide-July-2025.pdf) |
| GWRC live incident areas | Populated during activations — near-empty in peacetime, by design. | [endpoint](https://services2.arcgis.com/RS7BXJAO6ksvblJm/arcgis/rest/services/GWRC_EM_Incident_Areas_Layer_View/FeatureServer/0) |
| WREMO priority roads / URM buildings | Post-event road reopening priorities; 568 unreinforced-masonry buildings. | [P1](https://services2.arcgis.com/RS7BXJAO6ksvblJm/arcgis/rest/services/Wairarapa_Priority_1_Roads_%28WREMO%29/FeatureServer/0) · [P2](https://services2.arcgis.com/RS7BXJAO6ksvblJm/arcgis/rest/services/Wairarapa_Priority_2_Roads_%28WREMO%29/FeatureServer/0) · [P3](https://services2.arcgis.com/RS7BXJAO6ksvblJm/arcgis/rest/services/Wairarapa_Priority_3_Roads_%28WREMO%29/FeatureServer/0) · [URM](https://services2.arcgis.com/RS7BXJAO6ksvblJm/arcgis/rest/services/WgtnRegion_EQ_URM_Sts/FeatureServer/0) |
| FENZ live fires + fire season | Active fires, 2,597 burn permits, season-status polygons. Behind checkitsalright.nz. | [endpoint](https://utility.arcgis.com/usrsvcs/servers/b381ba9bdd4046c2b71a6b1a1e39da78/rest/services/FENZ/MapServer) |
| FENZ fire danger API | Point → nearest fire-weather station + daily rating. Risk payloads empty in winter. Pattern: `/api/v1/station/{lng}/{lat}`. | [example](https://www.checkitsalright.nz/api/v1/station/174.7762/-41.2865) |
| FENZ national incident CSVs | 8 years, CAD-sourced, **CC-BY 4.0**. No coordinates — geocode via Suburb + TLA. | [dataset](https://catalogue.data.govt.nz/dataset/fire-and-emergency-new-zealand-incident-data) |
| NEMA base-data org (`nzemgeo`) | 460 items: St John stations (224), Coastguard (62), LandSAR (64), surf lifesaving (150), police (339), historic CD declarations 1967–2017 (212), places of worship (2,593), 250 m population grid, Survey123 rapid-building-assessment schemas. | [org root](https://services.arcgis.com/XTtANUDT8Va4DLwI/arcgis/rest/services) |

Also: **WCC's Emergency Assistance Centres view**
(`WCC_Emergency_Assistance_Centres_(EACs)_VIEW` on the WCC org) is published but
**intentionally empty** — it populates when WCC activates centres in a real
event. Wire it in now and it lights up automatically.

## Earthquake & tsunami

GeoNet, all keyless, all CC-BY 3.0 NZ:

| Feed | Notes | Endpoint |
|---|---|---|
| Quake catalogue | Seconds-to-minutes latency. **Filter out `quality: "deleted"`** — retractions appear inline. | [endpoint](https://api.geonet.org.nz/quake?MMI=3) |
| CAP alerts | One CAP parser also handles the NOAA feeds below. | [endpoint](https://api.geonet.org.nz/cap/1.2/GPA1.0/feed/atom1.0/quake) |
| Intensity | Instrument MMI vs crowdsourced felt reports. | [measured](https://api.geonet.org.nz/intensity?type=measured) · [reported](https://api.geonet.org.nz/intensity?type=reported) |
| Strong motion | Per-station PGA/PGV; 173 stations in the Wellington bbox. Pattern: `/intensity/strong/processed/{publicID}`. | [example](https://api.geonet.org.nz/intensity/strong/processed/2020p666015) |
| **Harbour tsunami gauge** | 15-second sea level in the CBD. Detided residual = a ready-made tsunami/surge detector. | [endpoint](https://tilde.geonet.org.nz/v4/data/coastal/WLGT/water-height-detided/40/15s/nil/latest/6h) |
| DART deep-ocean buoys | ~1 h distant-source lead time. See gotchas below. | [endpoint](https://tilde.geonet.org.nz/v4/data/dart/NZB/water-height-detided/43/15m/nil/latest/1d) |
| GNSS deformation | Slow-slip transients at Wellington Airport — hazard building *before* an event. | [endpoint](https://tilde.geonet.org.nz/v4/data/gnss/WGTN/displacement/nil/1d/east/latest/30d) |
| FDSN waveforms | miniSEED obspy reads directly. HTTP 204 = not yet archived (incl. last ~24 h). WEL live channel: location `10`, `HHZ`. Pattern: `/fdsnws/{event\|station\|dataselect}/1/query`. | [service root](https://service.geonet.org.nz/) |
| Open-data S3 | Anonymous list+get. 1-minute tide files back to 2007 — replay a past tsunami through your detector. | [bucket](https://geonet-open-data.s3-ap-southeast-2.amazonaws.com/?list-type=2&delimiter=/) |
| Volcano + news | Ashfall/aviation relevance for Wellington. | [volcano](https://api.geonet.org.nz/volcano/val) · [news](https://api.geonet.org.nz/news/geonet) |

GNS ArcGIS server (`gis.gns.cri.nz`, keyless):

- **Fault Avoidance Zones** — `Active_Faults/NZActiveFaultDatasets/MapServer`,
  layer 7. Planning-grade: recurrence interval, slip rate, single-event
  displacement, avoidance and awareness zones. 56 features over Wellington. The
  catalogue's [`active-faults`](active-faults.md) covers layer 0 only.
- **EILD earthquake-induced landslide probability** — `EILD/EILD_V2_Map/MapServer`.
  Rasters at 100/250/500/1000-year PGA: which slopes fail after the quake. Use
  `/export` + `/identify`; the 512 m raster has CBD coverage, the finer ones
  return NoData there.
- **NZ Landslide Dam Database v1** — same folder. The outburst-flood secondary
  hazard.
- The `Landslides`, `LandslideResponse` and `NZAFD` folders are **empty** — don't
  hunt there.

International cross-checks (all keyless): UNESCO IOC 1-minute sea level
(`ioc-sealevelmonitoring.org/service.php?query=data&code=wlgt&period=0.2&format=json`
— NZ stations are keyed `country="NWZ"`), NOAA Pacific tsunami CAP
(`tsunami.gov/events/xml/PHEBAtom.xml`), USGS global quakes
(`earthquake.usgs.gov/earthquakes/feed/v1.0/summary/significant_week.geojson` —
GeoNet only catalogues NZ; Wellington's distant-source threat comes from the
wider Pacific Rim).

## Weather & sea state

| Source | Notes | Endpoint |
|---|---|---|
| Baring Head wave buoy | Hsig/Hmax, period, direction, 15-minute water temperature at the harbour entrance. **Only the site named `…Wave Buoy (North (A))` is live** — five similar names return stale data without erroring; check the last timestamp. Spaces must be `%20`, never `+`. | [example](https://hilltop.gw.govt.nz/Data.hts?Service=Hilltop&Request=GetData&Site=Wellington%20Harbour%20at%20Baring%20Head%20Wave%20Buoy%20%28North%20%28A%29%29&Measurement=Significant%20Wave%20Height%20%28Hsig%29&TimeInterval=P2D) |
| Hilltop beyond rivers | The catalogued server holds 3,339 sites total: soil moisture and soil temperature (antecedent-wetness prior for landslide scoring), beach water quality, coastal erosion transects. Every `.hts` filename resolves to the same store; site recency varies wildly. | [site list](http://hilltop.gw.govt.nz/AirQuality.hts?Service=Hilltop&Request=SiteList&Location=LatLong) |
| Open-Meteo | Five keyless APIs, CC-BY 4.0. The standout is **flood**: 30-day GloFAS ensemble river discharge, the only free forward-looking hydrology found. Returns UTC regardless of the `timezone` param. | [forecast](https://api.open-meteo.com/v1/forecast?latitude=-41.2865&longitude=174.7762&current=temperature_2m,wind_gusts_10m,precipitation) · [marine](https://marine-api.open-meteo.com/v1/marine?latitude=-41.34&longitude=174.85&current=wave_height,swell_wave_height) · [flood](https://flood-api.open-meteo.com/v1/flood?latitude=-41.13&longitude=175.07&daily=river_discharge&forecast_days=30) |
| LINZ tide predictions | Annual CSVs 2025–2029, Castlepoint too. Only this static host works — `www.linz.govt.nz` 403s scripts. Predicted tide + the WLGT detided residual = total water level. Trailing fields can be empty; parse defensively. | [Wellington 2026](https://static.charts.linz.govt.nz/tide-tables/maj-ports/csv/Wellington%202026.csv) |
| LAWA | Air quality, recreational water quality, groundwater and river ecology as direct .xlsx — the "is this reading unusual?" baseline. Media URLs use opaque slugs; scrape the page for current links. | [downloads](https://www.lawa.org.nz/download-data) |
| MetService JSON | Works keyless, **but every payload embeds a restricted-use notice** ("only with explicit permission from MetService"). Demo-only; the catalogued [`metservice-warnings`](metservice-warnings.md) CAP feed is the licence-safe path. | [forecast](https://www.metservice.com/publicData/localForecastwellington) · [obs](https://www.metservice.com/publicData/localObs_wellington) |
| NIWA tide + fire weather | Real endpoints, free key from the developer portal — worth one signup. CliFlo is retired; skip it for a weekend build. | [developer portal](https://developer.niwa.co.nz/) |

## Lifelines

| Source | Notes | Endpoint |
|---|---|---|
| Transpower live grid load | Wellington is zone `GZ8`, 5-minute MW. A step drop is probably the **fastest available signal of a mass Wellington outage**. No REST endpoint — the JSON is embedded in the page's `drupal-settings-json` blob. Companion consolidated page has Cook Strait HVDC flow. | [live load](https://www.transpower.co.nz/system-operator/live-system-and-market-data/live-load-data) |
| Metlink | The complete bus/train/ferry network graph as one keyless zip, ~weekly refresh — the offline evacuation-routing backbone. GTFS-RT vehicle positions/alerts need a free key — **register at opendata.metlink.org.nz before the event**. | [GTFS zip](https://static.opendata.metlink.org.nz/v1/gtfs/full.zip) |
| NZTA / Waka Kotahi org | 145 keyless services. Carriageway status: 1,015 SH segments with lanes and traffic volumes. Cameras: 13 in Wellington — the layer is metadata only; the picture itself is `trafficnz.info/camera/{id}.jpg` (still frames refreshed every few minutes, no video; rewrite the layer's `http://` URLs to https). Traffic counts: 1.27M Wellington rows — the region filter is the string `'09 - Wellington'`, plain `'Wellington'` silently returns nothing. | [carriageways](https://services.arcgis.com/CXBb7LAjgIIdcsPt/ArcGIS/rest/services/EmergencyManagement_CarriagewayStatus/FeatureServer/0) · [cameras](https://services.arcgis.com/CXBb7LAjgIIdcsPt/ArcGIS/rest/services/LiveCamerasNZTA_Public_View/FeatureServer/0) · [traffic counts](https://services.arcgis.com/CXBb7LAjgIIdcsPt/ArcGIS/rest/services/TMS_Telemetry_Sites/FeatureServer/0) |
| WCC street & water layers | Live council road closures, 452 street-light outages, and the 28-layer 3-waters network — hydrants, reservoirs, pump stations (the power-dependent single points of failure; cross-reference the outage feeds). | [closures](https://gis.wcc.govt.nz/arcgis/rest/services/Transportation/StreetEventsAndRoadClosures/MapServer/1) · [street lights](https://gis.wcc.govt.nz/arcgis/rest/services/Transportation/StreetLightOutages/MapServer/0) · [3 waters](https://gis.wcc.govt.nz/arcgis/rest/services/WaterServices/WCC_3_Waters_Underground_Services_Backup/MapServer) |
| Cook Strait ferries | Interislander: GraphQL (POST, query `readDisruptions`; introspection enabled) plus live sailings as JSON embedded in the arrivals page. Bluebridge: HTML scrape only. Both ferry sites **403 bare curl** — send a browser User-Agent. | [graphql](https://www.interislander.co.nz/graphql) · [sailings](https://www.interislander.co.nz/plan/arrivals-and-departures) · [bluebridge](https://www.bluebridge.co.nz/service-alerts/) |
| Wellington Airport | Full flights board as JSON in a `data-flights` script tag; cancellation ratio = air-lifeline availability. Append `&day=YYYY-MM-DD` for other days. 403s bare curl. | [arrivals](https://www.wellingtonairport.co.nz/flights/?direction=A) · [departures](https://www.wellingtonairport.co.nz/flights/?direction=D) |
| CentrePort harbour telemetry | Public Grafana: 1-minute tide at Queens Wharf incl. `residual_m` (**storm surge above astronomical tide — a direct inundation indicator**), wind at four wharf sites, Baring Head waves. Needs header `X-Grafana-Org-Id: 338`; the tide sourcePath is stored with a leading space (strip it); `/api/ds/query` always 500s — use the datasource proxy route. Rate-limit politely. | [dashboards](https://portweather-public.omcinternational.com) |
| Fuel & EV charging | OSM has 19 fuel stations with per-fuel tags (`fuel:diesel=yes` = generator/heavy-rescue refuelling) and 60 EV chargers. Query with `nwr` + `out center;`, not `node` — node-only silently undercounts. ODbL. | [overpass](https://overpass-api.de/api/interpreter) |
| Telecoms | Nothing public exists (Chorus or otherwise). | — |

## People & buildings

| Source | Notes | Endpoint |
|---|---|---|
| WCC GIS server | 100,501 building footprints (with base elevation and approximate height), 101,415 address points, community facilities, suburb boundaries — all serve `f=geojson&outSR=4326` directly. The layer titled "WCC Shelters" (746 records) is **bus shelters**. | [buildings](https://gis.wcc.govt.nz/arcgis/rest/services/PropertyAndBoundaries/BuildingFootprints/MapServer/0) · [addresses](https://gis.wcc.govt.nz/arcgis/rest/services/PropertyAndBoundaries/Address/MapServer/0) |
| MoE school directory | 2,578 schools with coordinates and rolls; 82 in Wellington City totalling 38,197 students. educationcounts.govt.nz blocks scripts; this data.govt.nz mirror regenerates daily at a stable URL. | [download](https://catalogue.data.govt.nz/dataset/c1923d33-e781-46c9-9ea1-d9b850082be4/resource/4b292323-9fcc-41f8-814b-3c7b19cf14b3/download) |
| EHINZ Social Vulnerability Indicators 2023 | Built specifically for natural hazards: SA2-level vulnerability across nine dimensions, 2013/2018/2023 series. Better for this job than NZDep, whose host blocks scripted downloads. | [dataset (xlsx)](https://www.ehinz.ac.nz/assets/Social-Vulnerability-Indicators/2025-SVI-update/Full_SVI_dataset_June2025.xlsx) |
| OSM via Overpass | Verified Wellington counts: 1,330 fire hydrants, 265 shelters, 123 toilets, 112 drinking-water points, 55 defibrillators (with location notes), 42 supermarkets, 33 pharmacies. Use the bbox `-41.36,174.70,-41.14,174.90` — the named-area query returns zero. `emergency=assembly_point` is 0; the hubs layer is the substitute. ODbL; cache — rate limits are aggressive. | [overpass](https://overpass-api.de/api/interpreter) |
| LINZ Data Service | Free instant key, CC-BY 4.0. 3.24M national building outlines, 2.42M weekly-refreshed addresses (**layer 123113**, not the older id tutorials cite), hospital/school footprints (105588), 1 m LiDAR DEM. Keyless basemap tiles via LINZ's documented public demo key. | [buildings](https://data.linz.govt.nz/layer/101290) · [addresses](https://data.linz.govt.nz/layer/123113) · [basemaps](https://basemaps.linz.govt.nz) |
| Stats NZ datafinder | Free key, CC-BY 4.0. 2023 census at SA1/SA2 and the **250 m estimated-resident-population grid** (201,693 cells): population grid × hazard polygon = a defensible "people affected" number with no boundary joins. The Koordinates catalogue APIs on LINZ, Stats and LRIS need **no key** for metadata — resolve layer ids and licences before anyone signs up. | [250 m grid](https://datafinder.stats.govt.nz/layer/119709) |

## Global feeds that work over Wellington

| Source | Notes | Endpoint |
|---|---|---|
| OpenSky Network | Live aircraft, anonymous. A sudden drop to zero movements is a fast unofficial airport-closure signal. | [endpoint](https://opensky-network.org/api/states/all?lamin=-41.6&lomin=174.5&lamax=-41.0&lomax=175.3) |
| Copernicus Sentinel | Anonymous OData search, free registration to download; Sentinel-2 revisits Wellington (tile T60GUV) roughly every 5 days. Sentinel is **not** in their STAC endpoint — use OData. | [OData catalogue](https://catalogue.dataspace.copernicus.eu/odata/v1/Products) |
| NASA FIRMS | Free key required (`DEMO_KEY` is rejected). Satellite active-fire over the NZ bbox `165,-47,179,-34` — the cross-check on FENZ's ground truth. | [get a key](https://firms.modaps.eosdis.nasa.gov/api/map_key/) |
| aisstream.io | Free key, WebSocket (`wss://stream.aisstream.io/v0/stream`) for harbour and Cook Strait vessel traffic. Volunteer-receiver-sourced — test Wellington coverage before committing a demo to it. No NZ-government public AIS feed exists. | [site](https://aisstream.io) |

## People at risk, cameras and comms

Added 2026-08-04 from a sweep of two adjacent repos (an aggregated NZ emergency
API, and a library of NZ data skills). All keyless, all verified.

| Source | Notes | Endpoint |
|---|---|---|
| **NZ Index of Deprivation 2023** | 32,746 SA1 polygons with decile 1–10; **1,936 intersect Wellington City**. The catalogue says where the hazard is — this says who is in it. Layer `0` SA1, `1` SA2. Licence not stated on the service; check before republishing. | [FeatureServer](https://services6.arcgis.com/ZVM1rEuVZjtC1Wwk/arcgis/rest/services/New_Zealand_Index_of_Deprivation_2023_WFL1/FeatureServer) |
| **NZTA traffic cameras** | 319 nationally, ~42 around Wellington, each with a live JPEG. Check `Offline` and `UnderMaintenance` — a dead camera still appears. | [cameras.json](https://www.journeys.nzta.govt.nz/assets/map-data-cache/cameras.json) |
| **NZTA delays** | 144 current entries, GeoJSON, companion to the camera feed. | [delays.json](https://www.journeys.nzta.govt.nz/assets/map-data-cache/delays.json) |
| **2degrees mobile outages** | Planned and unplanned, with location and affected area. Comms failure is not otherwise covered here. | [publishedOutages](https://api.2degrees.nz/outages/publishedOutages) |
| **Civil Defence EMA feed** | RSS of Emergency Mobile Alerts actually broadcast. Empty between events — that is normal. | [rss/pwp](https://alerthub.civildefence.govt.nz/rss/pwp) |

Two corrections to the lists above, from testing rather than assumption:

- `civildefence.govt.nz` is listed under dead ends. That is the main site; the
  **alerthub** subdomain does respond.
- One NZ publishes only a config file keylessly, and its outage list needs a
  GraphQL POST — so it is not a drop-in like 2degrees.

### Checked and not worth chasing

- **`hilltop.gw.govt.nz/data.hts`** — an alias of `Telemetry.hts`, not a second
  dataset. Identical 3,340 sites and 70 measurements per site.
- **LINZ title memorials** (Building Act s73/s74 natural-hazard memorials) —
  genuinely interesting, but needs a LINZ key, so out of scope here.

## Dead ends — verified, so nobody re-burns the time

- `civildefence.govt.nz` / `getready.govt.nz` — Cloudflare-blocked, no API. The
  NEMA ArcGIS feeds are where the data lives.
- `policedata.nz` — DNS dead; every crime-stats link on data.govt.nz is broken.
- `fireandemergency.nz/incidents` — Incapsula-blocked; use the FENZ ArcGIS
  service.
- GeoNet FITS API — decommissioned; use Tilde v4.
- WCC "Civil Defence Centres" service — deleted (HTTP 499); use the GWRC hubs
  layer.
- WCC / GWRC news RSS — 404; no alerts feed exists on either site.
- EQC / Toka Tū Ake — no claims open data or hazard-portal API.
- Hato Hone St John — no public incident API; the 2008 station layer on the NEMA
  org is the only spatial data.
- HDX — NZ results are all World Bank indicators, nothing emergency-specific.
- GWRC ArcGIS Hub (`data-gwrc.opendata.arcgis.com`) — DCAT lists 0 datasets;
  live data is on `mapping.gw.govt.nz`.
- GeoNet Tilde `envirosensor` domain — looks perfect (soil moisture, wind,
  rain) but has zero stations near Wellington; it is volcanic monitoring.
- data.govt.nz agency orgs — mostly executive-expense filler; the real EM data
  is in the ArcGIS services, not CKAN.
- Electra (Kāpiti) outages — the API works but the only key in the wild is the
  one inside their web app's JS bundle. That is their key, not open data — ask
  Electra instead of lifting it.

## Licensing at a glance

| Terms | Sources |
|---|---|
| CC-BY | GeoNet (3.0 NZ) · LINZ (4.0) · Stats NZ (4.0) · Open-Meteo (4.0) · FENZ incident CSVs (4.0) · WCC water tanks (3.0 NZ) · EHINZ SVI (4.0) |
| ODbL | OpenStreetMap / Overpass — attribution + share-alike |
| Restricted | GWRC hubs (CC BY-NC-ND 4.0) · WCC Emergency Routes ("consult WCC prior to use") · MetService JSON (embedded restricted-use notice — demo only) |
| Unstated | Most council/agency ArcGIS services publish no terms. Fine for the weekend; attribute the publisher; confirm before productising. HTML-scraped feeds (ferries, airport, Transpower) are public pages, not published open data. |

---

[← all datasets](README.md) · researched for the hackathon, verified 2026-08-04
