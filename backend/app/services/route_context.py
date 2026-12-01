"""Published counts and map context with source and observation dates."""
from datetime import timedelta
from math import ceil, floor

from flask import current_app
from shapely import LineString, Point, transform

from ..models import iso, utc
from ..validation import ApiError, coordinates, instant
from .mapping import point_of, project
from .providers import fetch

MELBOURNE_API = "https://data.melbourne.vic.gov.au/api/explore/v2.1/catalog/datasets/pedestrian-counting-system-"
MELBOURNE_DATA = MELBOURNE_API + "monthly-counts-per-hour/records"
MELBOURNE_MINUTES = MELBOURNE_API + "past-hour-counts-per-minute/records"
MELBOURNE_SENSORS = MELBOURNE_API + "sensor-locations/records"
POLICE_DATA = "https://data.police.uk/api/crimes-street/all-crime"
RESIDENTIAL = {"house", "detached", "semidetached_house", "terrace", "residential", "apartments", "bungalow", "dormitory"}


def route_distance(points):
    projection = project(points[0][1])
    line = transform(LineString(points), projection, interleaved=False)
    return lambda point: line.distance(Point(projection(*point)))


def neighbourhood(elements, points, retrieved_at, stale, data_at=None, radius=60, sampled=False, shops_only=False):
    nearby = route_distance(points)
    counts = {"shops": 0, "shops_with_hours": 0, "residential_buildings": None if shops_only else 0}
    shops = []
    seen = set()
    for item in elements:
        kind = (item.get("type"), item.get("id"))
        tags = item.get("tags", {})
        if not (tags.get("shop") or tags.get("building") in RESIDENTIAL) or kind in seen:
            continue
        point = point_of(item)
        if not point:
            continue
        metres = nearby(point)
        if metres > radius:
            continue
        seen.add(kind)
        if tags.get("shop") not in (None, "no", "vacant", "closed"):
            counts["shops"] += 1
            counts["shops_with_hours"] += bool(tags.get("opening_hours"))
            category = tags["shop"].replace("_", " ")[:80]
            shops.append(dict(id=f"{kind[0]}-{kind[1]}", name=(tags.get("name") or category.title())[:160],
                              category=category, coordinates=point, distance_m=round(metres),
                              hours=tags.get("opening_hours", "")[:300]))
        if not shops_only and tags.get("building") in RESIDENTIAL:
            counts["residential_buildings"] += 1
    shops.sort(key=lambda shop: (not shop["hours"], shop["distance_m"], shop["name"]))
    return dict(counts, radius_m=radius, source="OpenStreetMap contributors", observed_at=data_at,
                retrieved_at=retrieved_at, stale=stale, shop_markers=shops[:160], sampled=sampled)


def melbourne_area(center):
    lon, lat = center
    if not current_app.config["MELBOURNE_FOOTFALL"] or not (144.88 <= lon <= 145.00 and -37.86 <= lat <= -37.76):
        return None
    return f"within_distance(location, geom'POINT({lon:.2f} {lat:.2f})', 2km)"


def melbourne_records(center):
    area = melbourne_area(center)
    if not area:
        return None
    recent = (utc() - timedelta(days=45)).date().isoformat()
    return fetch("Melbourne Open Data", MELBOURNE_DATA, ttl=900, params={
        "where": f"{area} and sensing_date >= date'{recent}'", "limit": 100,
        "order_by": "sensing_date DESC, hourday DESC",
        "select": "location_id, location, sensing_date, hourday, pedestriancount",
    })


def melbourne_minutes(center):
    area = melbourne_area(center)
    if not area:
        return None
    catalogue, _, _ = fetch("Melbourne Open Data", MELBOURNE_SENSORS, ttl=86400, params={
        "where": f"{area} and status = 'A'", "select": "location_id, location", "limit": 100,
    })
    sensors = {row["location_id"]: row["location"] for row in catalogue["results"]
               if isinstance(row.get("location_id"), int) and row.get("location")}
    if not sensors:
        return None
    ids = ",".join(str(sensor) for sensor in sensors)
    day = (utc() - timedelta(hours=2)).date().isoformat()
    data, stamp, stale = fetch("Melbourne Open Data", MELBOURNE_MINUTES, ttl=300, params={
        "where": f"location_id in ({ids}) and sensing_datetime >= date'{day}'",
        "select": "location_id, sensing_datetime, total_of_directions",
        "order_by": "sensing_datetime DESC", "limit": 100,
    })
    now = utc()
    results = []
    for row in data["results"]:
        try:
            measured = instant(row["sensing_datetime"])
            if now - timedelta(hours=1) <= measured <= now:
                results.append(dict(row, location=sensors[row["location_id"]], observed_at=iso(measured)))
        except (TypeError, KeyError, ApiError):
            continue
    return (dict(results=results, interval="minute"), stamp, stale) if results else None


def melbourne_sources(center):
    results = []
    for lookup in (melbourne_minutes, melbourne_records):
        try:
            data = lookup(center)
            if data:
                results.append(data)
        except ApiError:
            continue
    return results


def melbourne_context(points, result):
    if not result:
        return None
    payload, retrieved_at, stale = result
    nearest = route_distance(points)
    interval = payload.get("interval", "hour")
    sensors = {}
    for row in payload.get("results", []):
        try:
            point = coordinates([row["location"]["lon"], row["location"]["lat"]])
            metres = nearest(point)
            count = int(row["total_of_directions" if interval == "minute" else "pedestriancount"])
            sensor = int(row["location_id"])
            if metres > 70 or count < 0:
                continue
            if interval == "minute":
                reading = {"observed_at": row["observed_at"]}
            else:
                hour = int(row["hourday"])
                if not 0 <= hour < 24:
                    continue
                reading = {"local_hour": f'{row["sensing_date"]} {hour:02d}:00'}
        except (KeyError, TypeError, ValueError, ApiError):
            continue
        sensors.setdefault(sensor, dict(reading, count=count, distance_m=round(metres)))
    if not sensors:
        return None
    return dict(source="City of Melbourne Pedestrian Counting System", retrieved_at=retrieved_at, stale=stale,
                timezone="Australia/Melbourne", interval=interval,
                sensors=sorted(sensors.values(), key=lambda s: s["distance_m"])[:10])


def police_records(points):
    if not current_app.config["UK_POLICE_CONTEXT"]:
        return None
    lons, lats = zip(*points)
    west, east, south, north = min(lons), max(lons), min(lats), max(lats)
    if not (-5.8 < west <= east < 2 and 49.9 < south <= north < 55.0 and max(east-west, north-south) < .05):
        return None
    # Request a coarse bounded area, avoiding transmission of exact route points.
    west, south = (floor((value-.003)*200)/200 for value in (west,south))
    east, north = (ceil((value+.003)*200)/200 for value in (east,north))
    poly = ":".join(f"{lat:.3f},{lon:.3f}" for lat,lon in ((south,west),(south,east),(north,east),(north,west)))
    return fetch("Police UK", POLICE_DATA, ttl=21600, params={"poly":poly})


def police_context(points, result):
    if not result:
        return None
    rows, retrieved_at, stale = result
    if not isinstance(rows, list):
        return None
    nearest = route_distance(points)
    hits = 0
    periods = set()
    for row in rows:
        try:
            point = coordinates([row["location"]["longitude"], row["location"]["latitude"]])
            month = row["month"]
            if isinstance(month, str):
                periods.add(month)
            if nearest(point) <= 200:
                hits += 1
        except (KeyError, TypeError, ApiError):
            continue
    if not periods:
        return None
    return dict(source="Police UK street-level data", retrieved_at=retrieved_at, stale=stale,
                periods=sorted(periods), approximate_reports=hits, radius_m=200)
