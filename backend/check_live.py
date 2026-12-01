"""Optional manual checks using public landmarks. Run separately from the unit suite."""
from app import create_app
from app.services import providers
from app.validation import ApiError

START = [77.59443, 12.97625]
END = [77.60334, 12.97557]


def main():
    app = create_app(dict(DEMO_MODE=False, CACHE_ENABLED=False))
    checks = [
        ("Nominatim", lambda: providers.geocode(query="Cubbon Park, Bengaluru"), lambda data: bool(data)),
        ("Open-Meteo", lambda: providers.weather(START, None), lambda data: data["score"] is not None),
        ("Overpass", lambda: providers.overpass([START], 250, False), lambda data: isinstance(data[0], list)),
        ("OpenRouteService foot-walking", lambda: providers.directions(START, END), lambda data: bool(data)),
    ]
    failed = False
    with app.app_context():
        for name, call, valid in checks:
            try:
                result = call()
                passed = valid(result)
                print(f"{name}: {'verified response' if passed else 'unexpected or empty response'}", flush=True)
                failed |= not passed
            except ApiError as error:
                print(f"{name}: {error.code} — {error}", flush=True)
                failed = True
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

