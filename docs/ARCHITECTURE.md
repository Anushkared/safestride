# System architecture

```mermaid
flowchart LR
    Visitor[Browser] --> React[React Router and Leaflet]
    React -->|Same-origin JSON| Flask[Flask REST API]
    Flask --> DB[(SQLite)]
    Flask --> Routing{Walking network}
    Routing --> Demo[Synthetic graph in demo mode]
    Routing --> Local[Configured local walking graph]
    Routing --> ORS[OpenRouteService walking candidates]
    Flask --> Geo[Nominatim explicit search]
    Flask --> Data[Overpass and Open-Meteo]
    Local --> Features[Evidence and geospatial analysis]
    Demo --> Features
    ORS --> Features
    Data --> Features
    DB --> Features
    Features --> Scoring[Scoring and route ranking]
    Scoring --> React
```

Flask initialises seven tables for preferences, history, saved routes, route analyses, reports, historical incidents and API cache. Anonymous ownership is enforced by indexed session-scoped queries. A new session uses a signed, HTTP-only cookie containing a random identifier. CSRF protection uses a custom request header, origin checks and restricted CORS. Production instances should keep database and signing key backups aligned. Eviction for raw API cache and analysis metadata occurs opportunistically as the service is used.

In current deployment, a signed session survives restarts when the installation retains its local session-key file or uses a configured secret. The bounded in-memory route cache retains recent backend-computed snapshots for saving. Route geometry goes to persistent storage only after the user saves a route. Opt-in history retains precise endpoints and can be cleared independently.

Use the same origin for UI and API in production. Apply HTTPS, request logging rules that omit query parameters, and shared rate limits before scaling. The default server binds to loopback.

