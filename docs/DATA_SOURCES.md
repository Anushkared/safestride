# Data sources and provenance

| Source | Use | Requirements |
|---|---|---|
| [OpenStreetMap tiles](https://operations.osmfoundation.org/policies/tiles/) | Real map viewport | Visible attribution. Respect browser caching, send a referrer and avoid bulk, offline or headless fetching. Configure a provider and matching attribution for heavier use. |
| [Nominatim](https://operations.osmfoundation.org/policies/nominatim/) | Explicit search and point lookup | Configure an honest identifying user agent. Public infrastructure permits at most one request per second. Search cache is enabled by default. There is no autocomplete. Self-host or use another suitable service for higher traffic. |
| [Overpass](https://wiki.openstreetmap.org/wiki/Overpass_API) | Corridor ways, lighting, crossings and nearby facilities | One bounded, batched request per route group. Public instances have fair-use resource limits. OSM data is attributed and subject to [ODbL](https://www.openstreetmap.org/copyright). |
| [OpenRouteService](https://playground.heigit.org/) | Pedestrian geometry and alternatives | Backend API key, `foot-walking`, documented [directions restrictions](https://openrouteservice.org/restrictions/). Default endpoint is HeiGIT. |
| [Open-Meteo](https://open-meteo.com/en/docs) | Current modelled weather and hourly forecast | [Non-commercial free tier](https://open-meteo.com/en/pricing) applies to prototype use. Use the correct endpoint and key for a commercial plan. |
| [Emergency Response Support System](https://www.mha.gov.in/emergency-response-support-system-erss) | India emergency number | User-initiated phone action. Phone and local emergency service availability depend on the caller's device and location. |

Sources can be incomplete or erroneous. Overpass map data can be reused temporarily if requests fail. Used stale records are marked and downweighted. User coordinates go to providers in real mode when needed. Search terms, rounded corridor map data and coarse weather are cached with provider-specific expiry. Real walking requests, reverse lookups and immediate facility lookups are excluded from persistent caches.

## Local network

Set `LOCAL_NETWORK_GEOJSON` to a curated pedestrian GeoJSON FeatureCollection. Each feature is a LineString with coincident longitude/latitude intersections and OSM-style properties such as `highway:footway`, `lit:yes`, `sidewalk:both`, `surface:paved`, and `oneway:foot:yes`. Features are split along their vertices, so preprocessing should preserve grade separation and authorised public access. Use a licensed extract, keep its coverage and release date separately, and verify topology and pedestrian access for the intended area before using it. The app snaps to a node within 75 m and returns mapped network geometry. Inadequate coverage or a disconnected path triggers provider candidate ranking if ORS is available.

## Historical records and moderation

CSV fields are `latitude,longitude,category,incident_timestamp,source,verification_status`. GeoJSON uses Point features with the same metadata excluding coordinate columns. Timestamps require an explicit timezone. Use only legally usable, verified records. Raw incident locations and report descriptions are excluded from public map data.

Run from the backend directory:

```powershell
..\.venv\Scripts\python.exe -m flask --app run import-incidents path/to/approved.csv
..\.venv\Scripts\python.exe -m flask --app run moderate-report 42 verified
```

Pending and rejected reports are visible to the submitter. Only verified and unexpired reports appear in public summaries. Moderate descriptions away from public output. Community reports do not feed route scores. Demo mode uses independent fictional features and does not read real historical records.

