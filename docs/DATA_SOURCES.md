# Data sources and provenance

| Source | Use | Requirements |
|---|---|---|
| [OpenStreetMap tiles](https://operations.osmfoundation.org/policies/tiles/) | Real map viewport | Visible attribution. Respect browser caching, send a referrer and avoid bulk, offline or headless fetching. Configure a provider and matching attribution for heavier use. |
| [Nominatim](https://operations.osmfoundation.org/policies/nominatim/) | Explicit search and point lookup | Configure an honest identifying user agent. Public infrastructure permits at most one request per second. Search cache is enabled by default. There is no autocomplete. Self-host or use another suitable service for higher traffic. |
| [Overpass](https://wiki.openstreetmap.org/wiki/Overpass_API) | Corridor ways, lighting, crossings and nearby facilities | One bounded, batched request per route group. Public instances have fair-use resource limits. OSM data is attributed and subject to [ODbL](https://www.openstreetmap.org/copyright). |
| [OpenRouteService](https://playground.heigit.org/) | Pedestrian geometry and alternatives | Backend API key, `foot-walking`, documented [directions restrictions](https://openrouteservice.org/restrictions/). Default endpoint is HeiGIT. |
| [FOSSGIS Valhalla](https://github.com/valhalla/valhalla#demo-server) | Key-free pedestrian routing for local trials | Uses `pedestrian` costing and an identifying `X-Client-Id`. The public demo has fair-use and rate limits. Before publishing to end users, follow FOSSGIS's notification policy or configure a suitable endpoint. |
| [City of Melbourne minute pedestrian counts](https://data.melbourne.vic.gov.au/explore/dataset/pedestrian-counting-system-past-hour-counts-per-minute/) | Recent readings at nearby active pedestrian sensors | The provider updates every 15 minutes. The app checks the feed with a five-minute cache, rejects readings more than one hour old, and uses [published hourly counts](https://data.melbourne.vic.gov.au/explore/dataset/pedestrian-counting-system-monthly-counts-per-hour/information/) when minute readings are unavailable. |
| [Police UK street-level data](https://data.police.uk/about/) | Approximate published incident counts in supported areas of England and Wales | Monthly Open Government Licence v3.0 data. The app requests the latest release using a coarse bounded area and a six-hour cache. The dashboard shows aggregates and publication months. |
| [Open-Meteo](https://open-meteo.com/en/docs) | Current modelled weather and hourly forecast | [Non-commercial free tier](https://open-meteo.com/en/pricing) applies to prototype use. Use the correct endpoint and key for a commercial plan. |
| [Emergency Response Support System](https://www.mha.gov.in/emergency-response-support-system-erss) | India emergency number | User-initiated phone action. Phone and local emergency service availability depend on the caller's device and location. |

Sources can be incomplete or erroneous. India requests prefer a [daily Geofabrik-backed Overpass mirror](https://wiki.openstreetmap.org/wiki/Overpass_API#Instances_with_data_only_for_a_specific_region). The configured global mirrors remain available as fallbacks. Covered routes in central Bengaluru and Davanagere can use local downloads retrieved within the last day with map data at most two days old. Other live Overpass results are refreshed on demand after 30 minutes. The app shows the map data timestamp alongside the retrieval time and labels older fallback data. Mapped streetlights are equipment records with unknown operating status. For walking routes, shop and residential building centres are counted within 60 m without exposing house addresses in the dashboard. Counts indicate mapped coverage and can be incomplete.

Shop hours are displayed as a count of records with hours tags. Shops and houses contribute no crowd estimate or safety score. Actual Melbourne hourly counts and approximate Police UK report totals appear as context without changing scoring. A lack of published data leaves the factor unknown. No interoperable public real-time crowd and incident feed for Bengaluru was verified. Published Karnataka reports describe aggregate statistics and are unsuitable as street-level measurements. [NCRB methodology](https://www.ncrb.mha.gov.in/uploads/files/CIIMethodology20231.pdf)

## Downloaded shop and streetlight CSVs

Run the exporter from the repository root. It queries OpenStreetMap and writes `bengaluru-places.csv` and `davanagere-places.csv` under `backend/instance/public-data/`. Each row carries its OSM ID, coordinates, source, licence and snapshot dates. Shop rows keep mapped names and published hours where available. The app reads the files automatically and uses matching downloaded shops when corridor data has no shops. Matched lamp locations supplement the route details. CSV counts have no weight in the safety score. Older snapshots are labelled and snapshots over 30 days old are ignored. OpenStreetMap coverage varies across both cities, and a mapped pole has unknown operating status.

```powershell
.\.venv\Scripts\python.exe backend/download_public_data.py --places-csv
```

For an offline import, download a dated `.osm.pbf` such as [OpenStreetMap France's Karnataka extract](https://download.openstreetmap.fr/extracts/asia/india/) or [Geofabrik's Southern Zone extract](https://download.geofabrik.de/asia/india/southern-zone/), install `osmium` in the local virtual environment and add `--osm-pbf path/to/extract.osm.pbf` to the export command. This path includes mapped shop nodes and ways and streetlight nodes. To convert an existing dated Overpass or SafeStride OSM JSON snapshot, use `--places-csv --city bengaluru --osm-json path/to/snapshot.json`. Refresh by rerunning the exporter or by replacing the source extract and rerunning the import.

User coordinates go to routing and mapping providers in real mode as required. Search terms, rounded corridor map data and coarse weather use provider-specific caching. Real walking requests use a brief in-memory cache. Reverse lookups and immediate facility lookups bypass persistent caches. Optional regional lookups use coarse areas. Set `MELBOURNE_FOOTFALL=false` or `UK_POLICE_CONTEXT=false` to disable the respective lookup.

## Local network

Set `LOCAL_NETWORK_GEOJSON` to a curated pedestrian GeoJSON FeatureCollection. Each feature is a LineString with coincident longitude/latitude intersections and OSM-style properties such as `highway:footway`, `lit:yes`, `sidewalk:both`, `surface:paved`, and `oneway:foot:yes`. Features are split along their vertices, so preprocessing should preserve grade separation and authorised public access. Use a licensed extract, keep its coverage and release date separately, and verify topology and pedestrian access for the intended area before using it. The app snaps to a node within 75 m and returns mapped network geometry. Inadequate coverage or a disconnected path uses a configured external pedestrian provider.

## Davanagere directory ZIP

Copy `davangere_separate_csv_tables.zip` to `backend/instance/public-data/`. The real-mode route planner reads the seven original tables from the archive and shows road lengths, named roads, shops, bus entries and colleges in the Davanagere directory. The shop rows retain the CSV hours and carry a separate location source once matched to the same address in the business's public store locator. Confirmed shops can be chosen as route endpoints and appear near the selected route. Directory hours may differ from the store's current published hours. City road lengths and the archive's unknown lighting entries carry no routing or scoring weight.

## Historical records and moderation

CSV fields are `latitude,longitude,category,incident_timestamp,source,verification_status`. GeoJSON uses Point features with the same metadata excluding coordinate columns. Timestamps require an explicit timezone. Use only legally usable, verified records. Raw incident locations and report descriptions are excluded from public map data.

Run from the backend directory:

```powershell
..\.venv\Scripts\python.exe -m flask --app run import-incidents path/to/approved.csv
..\.venv\Scripts\python.exe -m flask --app run moderate-report 42 verified
```

Pending and rejected reports are visible to the submitter. Only verified and unexpired reports appear in public summaries. Moderate descriptions away from public output. Community reports do not feed route scores. Demo mode uses independent fictional features and does not read real historical records.

