# SafeStride

**Your Safety Matters. Every Step.** A pedestrian route comparison app by Team Merge Conflicts.

SafeStride compares genuine walking alternatives using environmental and infrastructure evidence. It shows the observed score, the share of indicators covered, and confidence in the available evidence. Night Safety Mode gives mapped lighting and emergency facilities more weight. Scores are explainable heuristics and cannot guarantee personal safety.

## Run locally

Requires Python 3.11+ (tested with 3.12), Node.js 20.19+ or 22.12+ and npm. The default mode is a clearly labelled, offline demonstration. A local Flask server creates the SQLite database and session key automatically on first launch.

### Windows PowerShell

From the repository root in terminal 1:

```powershell
Copy-Item .env.example .env
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe backend/run.py
```

In terminal 2:

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

### macOS and Linux

From the repository root in terminal 1:

```sh
cp .env.example .env
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.txt
.venv/bin/python backend/run.py
```

In terminal 2:

```sh
cd frontend
npm ci
npm run dev
```

Open [SafeStride](http://127.0.0.1:5173). Flask serves the API on port 5000 and Vite proxies `/api`. SQLite defaults to `backend/instance/safestride.db`. Copy the environment example only during initial setup.

## Present in Chrome

From the project root, build the frontend and start the standalone local server:

```powershell
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe .\backend\run_local.py
```

Open [SafeStride in Chrome](http://127.0.0.1:8080/). The same server serves the website and API, so a Codex or Vite preview isn't needed. Use the default relative `VITE_API_BASE=/api` when building for this server. To present without internet, start the command with `--demo` after the script path. You can use `--port 8081` to run that fallback alongside the real-data server.

### Google Maps

After finding routes in real-data mode, use **Open directions in Google Maps** to send the start, destination and travel mode to Google Maps. Google calculates its own directions between those points.

To enable the embedded Google Maps basemap, enable billing and the **Map Tiles API** in Google Cloud. Create a browser API key restricted to the Map Tiles API and your site's HTTP referrers, such as `http://127.0.0.1:8080/*` and `http://127.0.0.1:5173/*` for local use. Set `VITE_GOOGLE_MAP_TILES_KEY` in your local root `.env` and rerun `npm run build` from `frontend`. Restart Vite if you use the development server. Vite includes this key in the browser bundle, so use a restricted browser key.

SafeStride continues to calculate its own routes and show its existing evidence and shop overlays. OpenStreetMap is the default basemap and serves as the fallback if Google Maps is unavailable. Offline demo mode uses the illustrative map.

## Live data

Set `DEMO_MODE=false` and restart Flask. In **Explore routes**, select **Try Bengaluru** or **Try Davanagere** for a public example, or search, enter coordinates or pick two map points. Live walking works through Valhalla's pedestrian profile without an API key for light local testing. A configured `ORS_API_KEY` selects OpenRouteService first. A curated pedestrian network configured through `LOCAL_NETWORK_GEOJSON` takes precedence within its connected coverage. Configure your own routing and geocoding endpoints for heavier traffic.

Real mode supports walking, cycling, motorbikes and cabs. The app accepts endpoints up to 35 km apart for walking, 200 km for cycling, and 500 km for motorbikes and cabs, subject to routing-provider limits and network coverage. Cab uses the car route profile and returns a driving estimate. The offline demo supports walking.

Mapped shops appear in the **Along this route** panel with their hours status and distance from the route. The open filter uses published weekly schedules and the shop's local time. Holiday, seasonal and other complex tags remain unknown. Longer road trips check selected route sections, and the panel labels that coverage. See [data sources](docs/DATA_SOURCES.md) for coverage and refresh intervals.

To download timestamped public samples of the data from the repository root:

```powershell
.\.venv\Scripts\python.exe backend/download_public_data.py
```

Files are written to `backend/instance/public-data/`. The samples document the providers and their coverage. Live routing requests use each route's own location and cache.

To refresh the central Bengaluru or Davanagere map and residential samples, run:

```powershell
.\.venv\Scripts\python.exe backend/download_public_data.py --city davanagere
.\.venv\Scripts\python.exe backend/download_public_data.py --city bengaluru
```

In real mode, both example trips can use the downloaded OpenStreetMap snapshots for mapped streets, shops, residential buildings and facilities. SafeStride uses a snapshot directly if it was retrieved within the last day, reports OpenStreetMap data at most two days old, and covers the whole requested corridor. Otherwise it tries a live map lookup and can fall back to a covered snapshot with source data up to 30 days old, with an older-snapshot label. Route geometry comes from the routing provider.

Deploy the Vite build behind HTTPS and proxy `/api` to the Flask backend on the same origin. Serve the SPA entry for client routes. Set `COOKIE_SECURE=true`, a persistent randomly generated `SECRET_KEY`, and `FRONTEND_ORIGIN` to the actual frontend origin if using cross-origin requests. Keep the SQLite database on a durable local volume. The built-in rate limiter and the short-lived save snapshot cache are process-local, so use one application process or add shared infrastructure before horizontal scaling.

## Features

- Explicit place search, manual coordinates, geolocation and interactive Leaflet with synced route controls.
- Up to three distinct walking paths, detour limits, shared-evidence comparisons and departure-time weather.
- Per-factor provenance, separate confidence and coverage, and night overlays for unlit and unknown segments.
- Anonymous preferences, saved snapshots, opt-in search history, and self-service deletion.
- Emergency call link, mapped facility proximity, consent-controlled location snapshots and route sharing.
- Community environmental reports with expiration, rate limits and server-console moderation.
- Deterministic no-network demo graph and synthetic indicators.

## Architecture

React Router, Vite, Tailwind, Lucide, Leaflet, Recharts and Framer Motion power the frontend. Flask, SQLAlchemy and SQLite support the REST API. Shapely matches OSM segments and NetworkX optimises configured local and demonstration walking graphs.

| Location | Purpose |
|---|---|
| `frontend/src` | Screens, Leaflet rendering, comparison and API client |
| `backend/app` | App factory, API, SQLite models and validation |
| `backend/app/services` | Providers, geometry, graph routing and safety scores |
| `backend/tests`, `frontend/e2e` | Deterministic and browser tests |
| `docs` | Architecture, API, algorithm, provider policies and demo |

## Tests and evaluation

From the root on PowerShell:

```powershell
Push-Location backend
..\.venv\Scripts\python.exe -m pytest -q
..\.venv\Scripts\python.exe evaluate.py --output ../docs/EVALUATION.md
Pop-Location
Push-Location frontend
npm.cmd test
npm.cmd run build
npm.cmd run e2e
Pop-Location
```

On macOS or Linux, replace the Python path with `../.venv/bin/python`, use `npm`, and run `npx playwright install chromium` before the first browser run. On Windows Playwright uses installed Edge by default. Override it with `PLAYWRIGHT_CHANNEL=chrome` if needed. Keep both development servers running in demo mode for browser tests. The live check is separate and may require credentials and network access:

```powershell
.\.venv\Scripts\python.exe backend/check_live.py
```

## Privacy and limitations

Geolocation is user-initiated. There is no background tracking. Saving a route retains its endpoints and analysed snapshot. Search history does the same only after opt-in. The API stores short-lived analysis metadata and caches provider map and weather responses where configured. Live routing, reverse geocoding and nearby facility lookups bypass the persistent response cache. Review provider policies before sending sensitive coordinates. Avoid including personal information in community reports.

Mapped tags can be sparse or outdated. Streetlights and facility operating status remain unverified. Facility distance is straight-line proximity. Footfall is observed only at participating sensors for the published intervals. Police UK counts describe anonymised historical locations. Incident scoring still requires legally usable verified imports. Route classifications and detour bounds operate on the graph or returned candidates. Walking searches support endpoints within 35 km where the pedestrian network connects them. Coverage varies by provider and location.

Future work includes verified local data partnerships, accessible routing profiles, externally validated indicator calibration, and shared infrastructure for production-scale traffic.

- [System architecture](docs/ARCHITECTURE.md)
- [REST API reference](docs/API.md)
- [Scoring and graph routing](docs/ALGORITHM.md)
- [Data provenance](docs/DATA_SOURCES.md)
- [Hackathon demo](docs/DEMO_GUIDE.md)
- [Executed algorithm evaluation](docs/EVALUATION.md)
- [Development checklist and delivery report](docs/DEVELOPMENT.md)
