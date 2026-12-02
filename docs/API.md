# REST API

Requests use `/api` with JSON. Browser mutations send `X-SafeStride-Request: 1` plus the signed session cookie. The dev proxy preserves same-origin access. Responses have `success`, `data`, `warnings`, and a UTC ISO `timestamp`. Errors have `success: false` and an `error` object with `code` and `message`. Typical statuses are 400 validation, 403 CSRF, 404 unavailable resource, 422 unreachable walk or domain constraint, 429 rate limit, 502 provider rejection and 503 provider unavailability.

| Method | Path | Request / response |
|---|---|---|
| GET | `/health` | Database readiness, mode, demo places, report categories |
| GET | `/locations/search` | `q` submitted search string, optional `india=false`. List of places |
| GET | `/locations/reverse` | `lat`, `lon`. Place or null |
| POST | `/routes` | Route payload below, with opt-in history recording |
| POST | `/routes/analyze`, `/routes/compare`, `/routes/optimize` | Same route payload and analysis without history recording |
| GET | `/safety/indicators`, `/safety/weights` | Factor labels and weight sets |
| GET | `/facilities/nearby` | `lat`, `lon`, optional `radius` 50–1,500 m. Mapped list and provenance |
| GET | `/weather` | `lat`, `lon`, optional timezone-aware `departure`. Weather indicator |
| GET / PUT | `/preferences` | Read preference object or send changed fields |
| GET / DELETE | `/history` | Read current-mode history or clear all history for the session |
| GET / POST | `/saved-routes` | Session snapshots, or save `{route_id, name?}` by current analysis ID |
| DELETE | `/saved-routes/:id` | Session-scoped numeric saved route ID |
| GET / POST | `/reports` | Own reports and verified public summaries. Submit `{coordinates, category, description?}` |
| GET | `/data-sources` | Current mode source metadata |

A place is `{"name":"Juniper Library","coordinates":[77.5918,12.9773]}`. All coordinate pairs use `[longitude, latitude]`. A route request sends `origin` and `destination` places, optionally `departure` as a timezone-aware ISO instant in the next six days, and optional `preferences` such as `{"night_mode":true,"safety_preference":0.8,"max_detour":30}`. Preferences also accept `theme` (light or dark), `map_theme` (standard or muted), `history_enabled` Boolean and `trusted_contact` display label.

Real routes also return `routing_source` and `route_context`. Its `osm`, `footfall` and `incident_reports` entries are independently nullable and include source and retrieval timestamps when present. Shop and residential building counts, published hourly footfall and monthly anonymised report totals are informational and do not affect the safety score.

Pass `travel_mode` as `walk` (default), `bicycle`, `motorbike` or `cab`. Non-walking requests use the corresponding Valhalla profile and return time-ranked alternatives with shop context. In `route_context.osm.shop_markers`, each returned shop has coordinates, straight-line distance from the route and its raw OpenStreetMap opening-hours tag when available. A `sampled` flag identifies bounded coverage on long routes.

When live shop matches are unavailable, `route_context.osm.downloaded` marks matches from a local OpenStreetMap CSV snapshot. `route_context.lamp_inventory` can show positive matches from the same CSV within 20 m, with source, snapshot dates, and up to 80 `[longitude, latitude]` marker coordinates. These equipment records carry no operating status and have no scoring weight.

`GET /api/datasets/davanagere` returns the imported reference tables when available in real mode, or `null`. `route_context.directory_shops` contains address-matched shop listings within the same corridor radius used for OSM shops. Coordinates and directory hours carry independent provenance. These listings have no scoring weight.

Route responses contain ordered `routes`, common evidence `comparison` with shared factor keys and scores, `strategy`, `mode` and `eligible_count`. Each route includes its stable geometry ID, GeoJSON LineString, walking metres/kilometres/seconds, additional distance/time, classification, favourable indicators, warnings, facility proximity, sources, and timestamp. `observed_score` and `ranking_score` are 0–100 or null. `confidence` and `data_coverage` are 0–1. Each factor has separate weight, effective weight, coverage, reliability, timestamps, type, source and explanation.

