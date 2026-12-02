"""Download bounded public examples without storing personal data or exact crime points."""
import argparse
import json
from functools import partial
from pathlib import Path

from app import create_app
from app.services.providers import osm_snapshot
from app.services.route_context import (MELBOURNE_DATA, MELBOURNE_MINUTES, POLICE_DATA,
                                        melbourne_minutes, melbourne_records, police_context, police_records)
from app.validation import ApiError

CITY_BOUNDS = {"bengaluru": (12.965,77.585,12.988,77.615), "davanagere": (14.448,75.902,14.482,75.939)}
LONDON_POINTS = [[-.1282, 51.5078], [-.1271, 51.5091]]
OSM_TAGS = {"highway", "lit", "shop", "building", "opening_hours", "amenity", "healthcare", "sidewalk", "surface", "foot", "access"}
RESIDENTIAL_TAGS = "^(house|detached|semidetached_house|terrace|residential|apartments|bungalow|dormitory)$"


def osm_export(items, retrieved, stale, observed, bounds=None):
    data = []
    for item in items:
        tags = item.get("tags", {})
        exported = {key: value for key, value in tags.items() if key in OSM_TAGS}
        if tags.get("name") and any(key in tags for key in ("shop","amenity","healthcare")):
            exported["name"] = tags["name"]
        data.append({**{key: item[key] for key in ("id","type","lat","lon","center","geometry") if key in item},
                     "tags": exported})
    return dict(source="OpenStreetMap contributors", licence="https://www.openstreetmap.org/copyright",
                retrieved_at=retrieved, data_timestamp=observed, stale=stale, bounds=bounds, elements=data)


def area_snapshot(bounds, query):
    south, west, north, east = bounds
    payload, stamp, stale = osm_snapshot(query, point=[(west+east)/2,(south+north)/2])
    return osm_export(payload["elements"], stamp, stale, payload.get("osm3s", {}).get("timestamp_osm_base"), bounds)


def osm_file(city):
    bounds = CITY_BOUNDS[city]
    area = "(" + ",".join(map(str,bounds)) + ")"
    query = (
        '[out:json][timeout:10][maxsize:33554432];'
        f'(way["highway"]{area};node["highway"~"^(street_lamp|crossing)$"]{area};);out geom;'
        f'(nwr["shop"]["shop"!~"^(no|vacant|closed)$"]{area};nwr["building"~"{RESIDENTIAL_TAGS}"]{area};'
        f'nwr["amenity"~"^(hospital|clinic|police)$"]{area};nwr["healthcare"~"^(hospital|clinic)$"]{area};);out center;'
    )
    return area_snapshot(bounds, query)


def residential_file(city):
    bounds = CITY_BOUNDS[city]
    area = "(" + ",".join(map(str,bounds)) + ")"
    return area_snapshot(bounds, f'[out:json][timeout:8];nwr["building"~"{RESIDENTIAL_TAGS}"]{area};out center 100;')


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
    parser.add_argument("--city", choices=CITY_BOUNDS, help="Download only this city's OpenStreetMap files.")
    args = parser.parse_args()
    app = create_app()
    output = args.output or Path(app.instance_path) / "public-data"
    output.mkdir(parents=True, exist_ok=True)
    cities = [args.city] if args.city else CITY_BOUNDS
    downloads = [(f"{city}-{kind}",partial(retrieve,city)) for city in cities
                 for kind,retrieve in (("osm",osm_file),("residential",residential_file))]
    if not args.city:
        downloads.extend([("melbourne-hourly-footfall",footfall_file), ("london-monthly-incidents",incidents_file),
                          ("melbourne-recent-footfall",minute_file)])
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
                destination = output / (name + ".json")
                if data.get("stale") and destination.is_file():
                    previous = json.loads(destination.read_text(encoding="utf-8"))
                    if (previous.get("data_timestamp") or previous.get("retrieved_at") or "") >= (
                        data.get("data_timestamp") or data.get("retrieved_at") or ""
                    ) and (not data.get("bounds") or previous.get("bounds")):
                        print(f"{name}: kept the existing snapshot; the provider only returned older or cached data", flush=True)
                        continue
                temporary = output / (name + ".tmp")
                temporary.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                temporary.replace(destination)
                print(f"{name}: {'saved cached snapshot' if data.get('stale') else 'downloaded'}", flush=True)
            except ApiError as error:
                failed = True
                print(f"{name}: {error.code} ({error})", flush=True)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
