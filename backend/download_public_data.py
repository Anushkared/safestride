"""Download bounded public examples without storing personal data or exact crime points."""
import argparse
import csv
import json
from functools import partial
from pathlib import Path
from tempfile import TemporaryDirectory

from app import create_app
from app.models import iso, utc
from app.services.mapping import point_of
from app.services.place_csv import FIELDS, LICENCE, SOURCE, read_places
from app.services.providers import osm_snapshot
from app.services.route_context import (MELBOURNE_DATA, MELBOURNE_MINUTES, POLICE_DATA,
                                        melbourne_minutes, melbourne_records, police_context, police_records)
from app.validation import ApiError, instant

CITY_BOUNDS = {"bengaluru": (12.965,77.585,12.988,77.615), "davanagere": (14.448,75.902,14.482,75.939)}
PLACE_BOUNDS = {"bengaluru": (12.91,77.54,13.045,77.67), "davanagere": (14.42,75.87,14.51,75.97)}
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


def place_query(city):
    area = "(" + ",".join(map(str, PLACE_BOUNDS[city])) + ")"
    return (f'[out:json][timeout:20];(nwr["shop"]["shop"!~"^(no|vacant|closed)$"]{area};'
            f'node["highway"="street_lamp"]{area};);out center;')


def extract_places(path, cities):
    try:
        import osmium
    except ImportError:
        raise ValueError("Install osmium in the local virtual environment to read .osm.pbf files.") from None
    with osmium.io.Reader(str(path)) as reader:
        observed = reader.header().get("osmosis_replication_timestamp")
    instant(observed)
    snapshots = {city: [] for city in cities}
    processor = osmium.FileProcessor(str(path), osmium.osm.NODE | osmium.osm.WAY).with_locations()
    processor.with_filter(osmium.filter.KeyFilter("shop", "highway"))
    for item in processor:
        shop = item.tags.get("shop")
        kind = item.type_str()
        lamp = kind == "n" and item.tags.get("highway") == "street_lamp"
        if not lamp and shop in (None, "", "no", "vacant", "closed"):
            continue
        if kind == "n":
            if not item.location.valid():
                continue
            lat, lon = item.location.lat, item.location.lon
        else:
            points = [(node.lat, node.lon) for node in item.nodes if node.location.valid()]
            if not points:
                continue
            lats, lons = zip(*points)
            lat, lon = (min(lats)+max(lats))/2, (min(lons)+max(lons))/2
        for city in cities:
            south, west, north, east = PLACE_BOUNDS[city]
            if south <= lat <= north and west <= lon <= east:
                tags = dict(highway="street_lamp") if lamp else dict(shop=shop, name=item.tags.get("name", ""),
                                                                    opening_hours=item.tags.get("opening_hours", ""))
                snapshots[city].append(dict(type="node" if kind == "n" else "way", id=item.id, lat=lat, lon=lon, tags=tags))
    return {city: dict(elements=snapshots[city], data_timestamp=observed, retrieved_at=iso(utc())) for city in cities}


def places_file(city, output, osm_json, extract=None):
    if osm_json:
        payload = json.loads(osm_json.read_text(encoding="utf-8-sig"))
        if payload.get("remark"):
            raise ValueError("The Overpass download is incomplete.")
        observed = payload.get("data_timestamp") or payload.get("osm3s", {}).get("timestamp_osm_base")
        retrieved = payload.get("retrieved_at") or iso(utc())
    elif extract is not None:
        payload = extract
        observed, retrieved = payload["data_timestamp"], payload["retrieved_at"]
    else:
        south, west, north, east = PLACE_BOUNDS[city]
        payload, retrieved, _ = osm_snapshot(place_query(city), point=[(west+east)/2, (south+north)/2])
        observed = payload.get("osm3s", {}).get("timestamp_osm_base")
    instant(observed)
    destination = output / f"{city}-places.csv"
    if destination.exists():
        _, previous, _ = read_places(destination, destination.stat().st_mtime_ns)
        if instant(previous) > instant(observed):
            print(f"{city}: kept newer CSV snapshot", flush=True)
            return
    counts = {"shop": 0, "street_lamp": 0}
    with TemporaryDirectory(dir=output) as staging:
        temporary = Path(staging) / destination.name
        with temporary.open("w", encoding="utf-8-sig", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS)
            writer.writeheader()
            for item in payload["elements"]:
                tags = item.get("tags", {})
                point = point_of(item)
                category = tags.get("shop")
                if point and category not in (None, "", "no", "vacant", "closed"):
                    kind = "shop"
                elif point and tags.get("highway") == "street_lamp":
                    kind = "street_lamp"
                else:
                    continue
                writer.writerow(dict(kind=kind, osm_type=item["type"], osm_id=item["id"], longitude=point[0],
                                     latitude=point[1], name=tags.get("name", "") if kind == "shop" else "",
                                     category=category or "", opening_hours=tags.get("opening_hours", "") if kind == "shop" else "",
                                     observed_at=observed, retrieved_at=retrieved, source=SOURCE, licence=LICENCE))
                counts[kind] += 1
        if not any(counts.values()):
            raise ValueError("The provider returned no shop or streetlight records.")
        read_places(temporary, temporary.stat().st_mtime_ns)
        temporary.replace(destination)
    print(f"{destination}: {counts['shop']} shops, {counts['street_lamp']} streetlights", flush=True)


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
    parser.add_argument("--places-csv", action="store_true", help="Download mapped shop and streetlight records as CSV.")
    input_files = parser.add_mutually_exclusive_group()
    input_files.add_argument("--osm-json", type=Path, help="Convert a previously downloaded Overpass JSON or SafeStride OSM snapshot.")
    input_files.add_argument("--osm-pbf", type=Path, help="Extract points from a dated OpenStreetMap .osm.pbf file using osmium.")
    args = parser.parse_args()
    if args.osm_json and not (args.city and args.places_csv):
        parser.error("--osm-json requires --city and --places-csv")
    if args.osm_pbf and not args.places_csv:
        parser.error("--osm-pbf requires --places-csv")
    app = create_app()
    output = args.output or Path(app.instance_path) / "public-data"
    output.mkdir(parents=True, exist_ok=True)
    cities = [args.city] if args.city else CITY_BOUNDS
    if args.places_csv:
        failed = False
        try:
            extract = extract_places(args.osm_pbf, cities) if args.osm_pbf else {}
        except (ApiError, OSError, RuntimeError, ValueError) as error:
            parser.exit(1, f"Could not read .osm.pbf: {error}\n")
        with app.app_context():
            for city in cities:
                try:
                    places_file(city, output, args.osm_json, extract.get(city))
                except (ApiError, OSError, ValueError, TypeError, KeyError, csv.Error) as error:
                    failed = True
                    print(f"{city}: {error}", flush=True)
        return int(failed)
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
