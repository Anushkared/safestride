# Development checklist and delivery report

- [x] React and Vite, Flask API and SQLite automatic initialisation.
- [x] Separate offline and live data modes.
- [x] Submitted location search, geolocation, map picking and provider adapters.
- [x] Day and night evidence models, shared-evidence comparison, graph routing and detour caps.
- [x] Map interactions, reporting, emergency assistance, snapshot sharing, preferences and saved routes.
- [x] Backend and frontend tests, desktop and mobile browser workflows, and the Vite production build executed.
- [x] Installation guidance, algorithms, API and provider provenance documented.

See [README](../README.md) for exact run commands, [architecture](ARCHITECTURE.md) for table and module details, [data provenance](DATA_SOURCES.md) for provider and import requirements, and the [demo sequence](DEMO_GUIDE.md) for the presentation.

## Verification

| Check | Observed result |
|---|---|
| Flask and SQLite | Local API started, all seven tables initialised, and the Vite proxy served the health endpoint |
| Pytest | 18 passed, including graph, mapped evidence, provider fallbacks, validation and session isolation |
| Vitest | 5 passed |
| Playwright with Edge | 3 workflows passed, including submitted search, comparison, night weights, saving, sharing, reporting, the emergency link and the 360 px layout |
| Vite production build | Succeeded |
| Algorithm evaluation | 180 fixture analyses executed across six configurations. See [measured results](EVALUATION.md) |
| Live Nominatim and Open-Meteo | Both returned usable responses for public Bengaluru landmark checks |
| Live Overpass | The default endpoint returned HTTP 406 from the verification environment. The mocked adapter check passed. Real analysis can proceed with lower mapped coverage. |
| Live OpenRouteService | Requires an API key. The adapter and fallback were exercised with deterministic test data. |

The default local setup is a hackathon build. Real measured footfall and curated historical incident datasets require separate data sources. Deployment load, real user safety outcomes and comprehensive OSM coverage are outside the local verification scope.

