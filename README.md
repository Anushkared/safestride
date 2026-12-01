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

## Live data

Set `DEMO_MODE=false`, add a backend-only `ORS_API_KEY` from the [HeiGIT account portal](https://account.heigit.org/), and set an identifying `GEOCODING_USER_AGENT` for Nominatim, such as `SafeStride/1.0 (maps@example.org)` with your own contact address. Restart Flask. You can still enter coordinates or pick points if geocoding is unavailable. A curated local pedestrian network can be configured through `LOCAL_NETWORK_GEOJSON` and takes precedence within its connected coverage. An unsuitable local path falls back to OpenRouteService candidate ranking.

Real mode uses OpenRouteService `foot-walking`, OpenStreetMap through Overpass and Nominatim, and Open-Meteo. Free Open-Meteo use is for evaluation and non-commercial use subject to its terms. For a paid plan configure `WEATHER_API_KEY` and the corresponding endpoint. See [data sources](docs/DATA_SOURCES.md) for policies, local network format and historical imports.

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

Mapped tags can be sparse or outdated. Street lights and mapped facilities have unverified operating status. Facility distance is straight-line proximity. Crowd activity remains unavailable outside the demo unless reliable data is added. Historical records require a legally usable source and verified imports. Route classifications and detour bounds operate on the graph or returned candidates. Public provider availability and local network completeness limit coverage.

Future work includes verified local data partnerships, accessible routing profiles, externally validated indicator calibration, and shared infrastructure for production-scale traffic.

- [System architecture](docs/ARCHITECTURE.md)
- [REST API reference](docs/API.md)
- [Scoring and graph routing](docs/ALGORITHM.md)
- [Data provenance](docs/DATA_SOURCES.md)
- [Hackathon demo](docs/DEMO_GUIDE.md)
- [Executed algorithm evaluation](docs/EVALUATION.md)
- [Development checklist and delivery report](docs/DEVELOPMENT.md)
