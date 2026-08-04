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
| Hubs with activation-guide PDFs | Upper Hutt copy; `Link` field deep-links each hub's guide on getprepared.nz. | [endpoint](https://services1.arcgis.com/H0o1MSouS8mlA3T1/arcgis/rest/services/Community_Emergency_Hubs_in_Wellington/FeatureServer/0) |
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

- **Baring Head wave buoy** — on the same Hilltop server as the river gauges.
  Hsig/Hmax, period, direction, 15-minute water temperature. **Only the site
  named `Wellington Harbour at Baring Head Wave Buoy (North (A))` is live** —
  five similarly named sites return stale data without erroring (some years
  old). Always check the last timestamp on any Hilltop series.
- **Hilltop beyond rivers** — the server holds 3,339 sites total: soil moisture
  and soil temperature (antecedent-wetness prior for landslide scoring), beach
  water-quality sites, coastal erosion transects. One backing store; every
  `.hts` filename resolves to the same catalogue.
- **Open-Meteo** — five keyless APIs (forecast, marine, air quality, ERA5
  archive), CC-BY 4.0. The standout is the **Flood API**
  (`flood-api.open-meteo.com/v1/flood?latitude=…&longitude=…&daily=river_discharge&forecast_days=30`)
  — 30-day GloFAS ensemble river discharge, the only free forward-looking
  hydrology found. Returns UTC regardless of the `timezone` param.
- **LINZ tide predictions** —
  `static.charts.linz.govt.nz/tide-tables/maj-ports/csv/Wellington%202026.csv`
  (2025–2029, Castlepoint too). Only this static host works; `www.linz.govt.nz`
  403s scripts. Predicted tide + the WLGT detided residual = total water level.
- **LAWA bulk downloads** — `lawa.org.nz/download-data`: air quality,
  recreational water quality, groundwater as direct .xlsx. Media URLs use opaque
  slugs — scrape the page for current links.
- **MetService undocumented JSON** — `metservice.com/publicData/localForecastwellington`
  and `localObs_wellington` work keyless, **but every payload embeds a
  restricted-use notice** ("may only be used with explicit permission from
  MetService"). Demo-only; the catalogued
  [`metservice-warnings`](metservice-warnings.md) CAP feed is the licence-safe
  path.
- **NIWA tide + fire-weather APIs** — real endpoints, free key from
  `developer.niwa.co.nz`. CliFlo is retired; skip it for a weekend build.

## Lifelines

- **Transpower live grid load** — Wellington is zone `GZ8`, 5-minute MW
  resolution. A step drop is probably the **fastest available signal of a mass
  Wellington outage** — it moves before lines-company feeds populate. No REST
  endpoint: the JSON is embedded in the page's `drupal-settings-json` blob at
  `transpower.co.nz/system-operator/live-system-and-market-data/live-load-data`.
  The companion consolidated page has Cook Strait HVDC flow.
- **Metlink** — full GTFS zip keyless
  (`static.opendata.metlink.org.nz/v1/gtfs/full.zip`); GTFS-RT vehicle
  positions/alerts need a free key — **register at opendata.metlink.org.nz
  before the event**.
- **NZTA ArcGIS org** (`services.arcgis.com/CXBb7LAjgIIdcsPt`, 145 services,
  keyless) — `EmergencyManagement_CarriagewayStatus` (1,015 SH segments with
  lanes and traffic volumes), `LiveCamerasNZTA_Public_View` (13 Wellington
  cameras with live JPEGs — URLs are `http://`, rewrite to https),
  `TMS_Telemetry_Sites` (1.27M Wellington traffic-count rows — the region filter
  is the string `'09 - Wellington'`, plain `'Wellington'` silently returns
  nothing), EV chargers, rail, ports, safe stopping areas.
- **WCC server layers** (`gis.wcc.govt.nz`, keyless) — live street
  closures (`Transportation/StreetEventsAndRoadClosures`), 452 street-light
  outages, the full 28-layer 3-waters network (hydrants, reservoirs, pump
  stations — the power-dependent single points of failure; cross-reference
  against the outage feeds), community facilities with addresses and phone
  numbers.
- **Cook Strait** — Interislander has a GraphQL endpoint
  (`POST interislander.co.nz/graphql`, query `readDisruptions`; introspection
  enabled) and live sailings as JSON embedded in the arrivals page. Bluebridge
  is HTML-scrape only. Both ferry sites and Wellington Airport **403 bare
  curl** — send a browser User-Agent.
- **Wellington Airport flights** —
  `wellingtonairport.co.nz/flights/?direction=A&day=YYYY-MM-DD`, JSON in a
  `data-flights` script tag. Cancellation ratio = air-lifeline availability.
- **CentrePort harbour telemetry** — public Grafana at
  `portweather-public.omcinternational.com`: 1-minute tide at Queens Wharf
  including `residual_m` (**storm surge above astronomical tide — a direct
  inundation indicator**), wind at four wharf sites, Baring Head waves. Needs
  header `X-Grafana-Org-Id: 338`; the tide sourcePath is stored with a leading
  space (strip it); the `/api/ds/query` route always 500s — use the datasource
  proxy route. Commercial telemetry published for display; rate-limit politely.
- **Fuel & EV** — OSM has 19 fuel stations with per-fuel tags
  (`fuel:diesel=yes` = generator/heavy-rescue refuelling) and 60 EV chargers.
  Query with `nwr` + `out center;`, not `node` — node-only silently undercounts.
- **Telecoms** — nothing public exists (Chorus or otherwise).

## People & buildings

- **WCC GIS server** — 100,501 building footprints (with base elevation and
  approximate height), 101,415 address points, community centres, libraries,
  toilets, suburb boundaries. All serve `f=geojson&outSR=4326` directly. The
  layer titled "WCC Shelters" (746 records) is **bus shelters**.
- **MoE school directory** — 2,578 schools with coordinates and rolls; 82 in
  Wellington City totalling 38,197 students. educationcounts.govt.nz blocks
  scripts; the data.govt.nz mirror regenerates daily (dataset
  `c1923d33-e781-46c9-9ea1-d9b850082be4`).
- **EHINZ Social Vulnerability Indicators 2023** — built specifically for
  natural hazards: SA2-level vulnerability across nine dimensions, 2013/2018/2023.
  Direct download at `ehinz.ac.nz` (Full_SVI_dataset_June2025.xlsx). Better for
  this job than NZDep, whose Otago host blocks scripted downloads.
- **OSM via Overpass** — verified Wellington counts: 1,330 fire hydrants, 265
  shelters, 123 public toilets, 112 drinking-water points, 55 defibrillators
  (with location notes), 42 supermarkets, 33 pharmacies. Use a bbox
  (`-41.36,174.70,-41.14,174.90`) — the named-area query returns zero. ODbL
  (attribution + share-alike). Rate limiting is aggressive; cache.
  `emergency=assembly_point` is 0 in Wellington — the hubs layer is the
  substitute.
- **LINZ Data Service** (free instant key, CC-BY 4.0) — 3.24M national building
  outlines (layer 101290), 2.42M weekly-refreshed addresses (**layer 123113**,
  not the older "NZ Street Address" id tutorials cite), hospital/school
  footprints (105588), 1 m LiDAR DEM, 2025-26 Wellington aerials. Keyless
  basemap tiles exist via LINZ's documented public demo key on
  `basemaps.linz.govt.nz`.
- **Stats NZ datafinder** (free key, CC-BY 4.0) — 2023 census at SA1/SA2 and the
  **250 m estimated-resident-population grid** (layer 119709, 201,693 cells):
  population grid × hazard polygon = a defensible "people affected" number with
  no boundary joins. The Koordinates catalogue/metadata APIs on LINZ, Stats and
  LRIS need **no key** — resolve layer ids and licences before anyone signs up.

## Global feeds that work over Wellington

- **OpenSky Network** — live aircraft, anonymous:
  `opensky-network.org/api/states/all?lamin=-41.6&lomin=174.5&lamax=-41.0&lomax=175.3`.
  A sudden drop to zero movements is a fast unofficial airport-closure signal.
- **Copernicus Sentinel** — anonymous OData search, free registration to
  download; Sentinel-2 revisits Wellington (tile T60GUV) roughly every 5 days.
  Sentinel is **not** in their STAC endpoint — use OData.
- **NASA FIRMS** (free key) — satellite active-fire over the NZ bbox
  `165,-47,179,-34`; the cross-check on FENZ's ground truth.
- **aisstream.io** (free key) — WebSocket AIS for harbour and Cook Strait
  traffic. Volunteer-receiver-sourced: test Wellington coverage before
  committing a demo to it. No NZ-government public AIS feed exists.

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
