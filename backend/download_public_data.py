"""Download bounded public examples without storing personal data or exact crime points."""
import argparse
import json
from pathlib import Path

from app import create_app
from app.services.providers import osm_snapshot, overpass_corridor
from app.services.route_context import (MELBOURNE_DATA, MELBOURNE_MINUTES, POLICE_DATA,
                                        melbourne_minutes, melbourne_records, police_context, police_records)
from app.validation import ApiError

BENGALURU_POINTS = [[77.5835, 12.9275], [77.5850, 12.9290], [77.5870, 12.9290]]
LONDON_POINTS = [[-.1282, 51.5078], [-.1271, 51.5091]]
OSM_TAGS = {"highway", "lit", "shop", "building", "opening_hours", "amenity", "healthcare", "sidewalk", "surface", "foot", "access"}


def osm_file():
    items, retrieved, stale, observed = overpass_corridor(BENGALURU_POINTS)
    data = [{**{key: item[key] for key in ("id", "type", "lat", "lon", "center", "geometry") if key in item},
             "tags": {key: value for key, value in item.get("tags", {}).items() if key in OSM_TAGS}}
            for item in items]
    return dict(source="OpenStreetMap contributors", licence="https://www.openstreetmap.org/copyright",
                retrieved_at=retrieved, data_timestamp=observed, stale=stale, elements=data)


def residential_file():
    query = ('[out:json][timeout:8];nwr["building"~"^(house|detached|semidetached_house|terrace|residential|apartments|bungalow)$"]'
             '(12.90,77.55,12.97,77.63);out center 100;')
    payload, stamp, stale = osm_snapshot(query, point=BENGALURU_POINTS[0])
    items = [{key: item[key] for key in ("id", "type", "lat", "lon", "center", "tags") if key in item}
             for item in payload["elements"]]
    for item in items:
        item["tags"] = {"building": item["tags"]["building"]}
    return dict(source="OpenStreetMap contributors", licence="https://www.openstreetmap.org/copyright",
                retrieved_at=stamp, data_timestamp=payload.get("osm3s", {}).get("timestamp_osm_base"),
                stale=stale, elements=items)


def footfall_file():
    if not (result := melbourne_records([144.96, -37.81])):
        raise ApiError("EMPTY_DATASET", "Hourly footfall is unavailable.")
    payload, retrieved_at, stale = result
    return dict(source=MELBOURNE_DATA, licence="CC BY", retrieved_at=retrieved_at, stale=stale, records=payload["results"])


def minute_file():
    result = melbourne_minutes([144.96, -37.81])
    if not result:
        return None
    payload, retrieved_at, stale = result
    return dict(source=MELBOURNE_MINUTES, licence="CC BY", retrieved_at=retrieved_at, stale=stale, records=payload["results"])


def incidents_file():
    result = police_context(LONDON_POINTS, police_records(LONDON_POINTS))
    if not result:
        raise ApiError("EMPTY_DATASET", "No dated Police UK data was available for the sample area.")
    return dict(result, source_url=POLICE_DATA, licence="https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, help="Destination directory. Defaults to backend/instance/public-data.")
    args = parser.parse_args()
    app = create_app()
    output = args.output or Path(app.instance_path) / "public-data"
    output.mkdir(parents=True, exist_ok=True)
    downloads = (("bengaluru-osm", osm_file), ("bengaluru-residential", residential_file),
                 ("melbourne-hourly-footfall", footfall_file), ("london-monthly-incidents", incidents_file),
                 ("melbourne-recent-footfall", minute_file))
    failed = False
    with app.app_context():
        for name, retrieve in downloads:
            try:
                data = retrieve()
                if data is None:
                    print(f"{name}: no fresh records published", flush=True)
                    continue
                if not data.get("elements", data.get("records", data.get("periods"))):
                    raise ApiError("EMPTY_DATASET", "The provider returned no published records.")
                temporary = output / (name + ".tmp")
                temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                temporary.replace(output / (name + ".json"))
                print(f"{name}: downloaded", flush=True)
            except ApiError as error:
                failed = True
                print(f"{name}: {error.code} ({error})", flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
