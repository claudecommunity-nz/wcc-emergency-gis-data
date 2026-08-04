# Dataset endpoints

**[Explore these interactively →](https://claudecommunity-nz.github.io/wcc-emergency-gis-data/)**

One page per dataset. Ids are stable — use them with `wcc_gis`.

```python
import wcc_gis
wcc_gis.search('flood')                 # find one
wcc_gis.features('tsunami-evacuation-zones', limit=5)   # rows in WGS84
```

**[Live telemetry](live-telemetry.md)** — river level, flow and rainfall from Greater Wellington's Hilltop server. Not in the spreadsheet, and the only real-time regional feed here.

**[Additional sources](additional-sources.md)** — 60+ verified feeds for the hackathon: emergency alerts, power and water outages, GeoNet's live tsunami gauges, transport status, population layers — plus the dead ends already ruled out.

## Wellington City Council

| id | Dataset | Theme | Features | Status |
|---|---|---|---:|---|
| [`coastal-inundation-medium`](coastal-inundation-medium.md) | Medium Coastal Inundation Hazard (Proposed District Plan) | Coastal Inundation | 3 | live |
| [`coastal-inundation-high`](coastal-inundation-high.md) | High Coastal Inundation Hazard (Proposed District Plan) | Coastal Inundation | 2 | live |
| [`stream-corridor`](stream-corridor.md) | Stream Corridor Flood Zone (Proposed District Plan) | Flood data | — | live |
| [`overland-flowpath`](overland-flowpath.md) | Overland Flowpath (Proposed District Plan) | Flood data | — | live |
| [`ponding-areas`](ponding-areas.md) | Ponding Inundation Area (Proposed District Plan) | Flood data | — | live |
| [`flood-depths`](flood-depths.md) | Wellington City Modelled Flood Depths | Flood data | — | live |
| [`landslide-features`](landslide-features.md) | Landslide Morphology: Geomorphic Features (GNS SLIDE) | Landslides | — | live |
| [`landslide-process`](landslide-process.md) | Landslide Morphology: Geomorphic Process (GNS SLIDE) | Landslides | — | live |
| [`landslide-materials`](landslide-materials.md) | Landslide Morphology: Interpreted Materials (GNS SLIDE) | Landslides | 9215 | live |
| [`earthquake-prone-buildings`](earthquake-prone-buildings.md) | Earthquake-Prone Building Locations | Earthquake Hazard data | 480 | live |
| [`tsunami-evacuation-zones`](tsunami-evacuation-zones.md) | Tsunami Evacuation Zones (Wellington City) | Earthquake Hazard data | 19 | live |
| [`tsunami-hazard-overlay`](tsunami-hazard-overlay.md) | Tsunami Hazard Overlay (Proposed District Plan) | Earthquake Hazard data | — | live |
| [`fault-hazard-overlay`](fault-hazard-overlay.md) | Fault Hazard Overlays (Proposed District Plan) | Earthquake Hazard data | — | live |
| [`liquefaction-overlay`](liquefaction-overlay.md) | Liquefaction Hazard Overlay (Proposed District Plan) | Earthquake Hazard data | 9 | live |
| [`slope-degrees`](slope-degrees.md) | Slope in Degrees (1 m LiDAR) | Other useful data | — | live |
| [`slope-over-25`](slope-over-25.md) | Slope Over 25 Degrees (1 m LiDAR) | Other useful data | — | live |
| [`wind-zones`](wind-zones.md) | Wind Zones | Other useful data | 118 | live |
| [`soil-classification`](soil-classification.md) | Soil Classification (Wellington City) | Other useful data | 91 | live |
| [`transport-sensors`](transport-sensors.md) | Transport Sensor Cut Lines | Other useful data | 408 | live |
| [`roads`](roads.md) | Road Categories | Other useful data | 5017 | live |
| [`footpaths`](footpaths.md) | Footpaths | Other useful data | 8130 | live |
| [`parks-tracks`](parks-tracks.md) | Parks Tracks | Other useful data | 1593 | live |
| [`tree-cover`](tree-cover.md) | Tree Cover | Other useful data | 160137 | live |
| [`emergency-water-tanks`](emergency-water-tanks.md) | Emergency Water Tank Locations (WCC) | Emergency Management | 45 | live |
| [`emergency-routes`](emergency-routes.md) | Post-Quake Emergency Routes (WCC) | Emergency Management | 429 | live |

## Greater Wellington Regional Council

| id | Dataset | Theme | Features | Status |
|---|---|---|---:|---|
| [`sea-level-rise`](sea-level-rise.md) | Sea Level Rise Model Grids (1-5 m above MHWS-10) | Sea Level Rise | — | live |
| [`storm-surge`](storm-surge.md) | Storm Surge Coastal Flooding Susceptibility | Coastal Inundation | — | live |
| [`flood-hazard-areas`](flood-hazard-areas.md) | Flood Hazard Areas (50/100/400-year ARI) | Flood Data | — | live |
| [`flood-exposure-map`](flood-exposure-map.md) | Regional Flood Exposure Web Map | Flood Data | — | not public |
| [`river-levels-viewer`](river-levels-viewer.md) | River Levels & Rainfall Viewer | Flood Data | 47 | page only |
| [`rainfall-observations`](rainfall-observations.md) | Rainfall Observations (Hilltop telemetry) | Flood Data | 47 | page only |
| [`climate-wind-magnitude`](climate-wind-magnitude.md) | Climate projection: windy days magnitude (99th percentile daily mean wind, % change) | Climate Data | — | live |
| [`climate-windy-days`](climate-windy-days.md) | Climate projection: windy days over 10 m/s (change in days per year) | Climate Data | — | live |
| [`climate-hot-days`](climate-hot-days.md) | Climate projection: hot days over 25°C (change in days per year) | Climate Data | — | live |
| [`climate-cold-nights`](climate-cold-nights.md) | Climate projection: cold nights (decrease in days per year) | Climate Data | — | live |
| [`climate-mean-temp`](climate-mean-temp.md) | Climate projection: mean temperature (annual change, °C) | Climate Data | — | live |
| [`climate-min-temp`](climate-min-temp.md) | Climate projection: mean minimum temperature (annual change, °C) | Climate Data | — | live |
| [`climate-max-temp`](climate-max-temp.md) | Climate projection: mean maximum temperature (annual change, °C) | Climate Data | — | live |
| [`climate-diurnal-range`](climate-diurnal-range.md) | Climate projection: diurnal temperature range (annual change, °C) | Climate Data | — | live |
| [`climate-ped`](climate-ped.md) | Climate projection: potential evapotranspiration deficit (change in mm per year) | Climate Data | — | live |
| [`climate-ped-days`](climate-ped-days.md) | Climate projection: PED days over 300 mm (change in days per year) | Climate Data | — | live |
| [`climate-soil-moisture-deficit`](climate-soil-moisture-deficit.md) | Climate projection: soil moisture deficit days (change in days per year) | Climate Data | — | live |
| [`climate-dry-days`](climate-dry-days.md) | Climate projection: dry days under 1 mm (change in days per year) | Climate Data | — | live |
| [`climate-wet-days-1mm`](climate-wet-days-1mm.md) | Climate projection: wet days over 1 mm (change in days per year) | Climate Data | — | live |
| [`climate-wet-days-25mm`](climate-wet-days-25mm.md) | Climate projection: wet days over 25 mm (change in days per year) | Climate Data | — | live |
| [`climate-total-rainfall`](climate-total-rainfall.md) | Climate projection: total rainfall (% change per year) | Climate Data | — | live |
| [`climate-daily-rainfall`](climate-daily-rainfall.md) | Climate projection: daily rainfall, 99th percentile (% change) | Climate Data | — | live |
| [`climate-gdd-5c`](climate-gdd-5c.md) | Climate projection: growing degree days, base 5°C (change in GDD per year) | Climate Data | — | live |
| [`climate-solar-radiation`](climate-solar-radiation.md) | Climate projection: solar radiation (annual % change) | Climate Data | — | live |
| [`climate-humidity`](climate-humidity.md) | Climate projection: relative humidity (annual % change) | Climate Data | — | live |
| [`climate-gdd-10c`](climate-gdd-10c.md) | Climate projection: growing degree days, base 10°C (change in GDD per year) | Climate Data | — | live |
| [`climate-snow-days`](climate-snow-days.md) | Climate projection: snow days (decrease in days per year) | Climate Data | — | live |
| [`landslide-lines`](landslide-lines.md) | Landslide Lines (GNS QMap 1:250k) | Landslides | 192 | live |
| [`slope-failure`](slope-failure.md) | Earthquake-Induced Slope Failure Susceptibility | Landslides | 4682 | live |
| [`liquefaction-regional`](liquefaction-regional.md) | Earthquake Liquefaction Potential (Regional) | Earthquake Hazard data | 502 | live |
| [`tsunami-zones-regional`](tsunami-zones-regional.md) | Tsunami Evacuation Zones (Wellington Region, 2019) | Earthquake Hazard data | 60 | live |
| [`active-faults`](active-faults.md) | NZ Active Faults (1:250k) | Earthquake Hazard data | 10281 | live |
| [`soil-classification-regional`](soil-classification-regional.md) | Soil Classification (Regional) | Earthquake Hazard data | 4719 | no link |
| [`community-emergency-hubs`](community-emergency-hubs.md) | Community Emergency Hubs (WREMO) | Emergency Management | 126 | live |
| [`water-network-faults`](water-network-faults.md) | Wellington Water Network Faults (live) | Lifelines | 1509 | live |

## National

| id | Dataset | Theme | Features | Status |
|---|---|---|---:|---|
| [`riskscape-coastal`](riskscape-coastal.md) | Coastal Hazard Exposure, Impacts & Risk (RiskScape) | — | — | page only |
| [`nz-searise`](nz-searise.md) | Sea-Level Rise & Vertical Land Movement (NZ SeaRise) | — | — | page only |
| [`beach-exposure`](beach-exposure.md) | NZ Beach Exposure to Wave & Swell Energy | — | 1790 | live |
| [`coastal-erosion-index`](coastal-erosion-index.md) | Coastal Sensitivity Index: Erosion | — | 1811 | live |
| [`coastal-hinterland`](coastal-hinterland.md) | NZ Coastal Classification: Hinterland Characteristics | — | 1811 | live |
| [`coastal-inundation-index`](coastal-inundation-index.md) | Coastal Sensitivity Index: Inundation | — | 1811 | dead link |
| [`coastal-landform`](coastal-landform.md) | NZ Coastal Classification: Coastal Landform Type | — | 1790 | live |
| [`groundwater-monitoring`](groundwater-monitoring.md) | National Groundwater Monitoring Programme | — | — | page only |
| [`metservice-warnings`](metservice-warnings.md) | MetService Weather Warnings (CAP) | — | 5 | live |
| [`nzta-warnings`](nzta-warnings.md) | NZTA Highway Warnings | — | — | live |
| [`shaking-layers`](shaking-layers.md) | GNS ShakingLayers (Ground Motion) | — | — | live |
| [`deprivation-2023`](deprivation-2023.md) | NZ Index of Deprivation 2023 (SA1) | Population | 32746 | live |
| [`nema-cap-alerts`](nema-cap-alerts.md) | NEMA Emergency Mobile Alert polygons (CAP) | Emergency Management | 108 | live |
| [`electricity-outages`](electricity-outages.md) | National electricity outages (NEMA) | Lifelines | 42 | live |
| [`coastal-flood-1pct-aep`](coastal-flood-1pct-aep.md) | NZ 1% AEP extreme sea-level flooding (NIWA, Paulik et al. 2023) | Coastal Inundation | — |  |

