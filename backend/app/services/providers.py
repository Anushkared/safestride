import hashlib
import json
import threading
import time
from datetime import timedelta
from functools import lru_cache
from math import isfinite
from pathlib import Path
from urllib.parse import urlencode

import requests
from flask import current_app
from sqlalchemy.dialects.sqlite import insert

from ..models import ApiCache, db, iso, utc
from ..validation import ApiError, distance, instant
from .safety import indicator

_interval = {"Nominatim": 1.1, "Overpass": 1.1, "OpenRouteService": .5, "Open-Meteo": .2,
             "Valhalla": 1.1, "Melbourne Open Data": 1.1, "Police UK": 1.1}
_locks = {name: threading.Lock() for name in _interval}
_next = {name: 0 for name in _locks}
_single_attempt = {"Nominatim", "Valhalla", "Overpass", "Melbourne Open Data", "Police UK"}
COSTING = {"walk": "pedestrian", "bicycle": "bicycle", "motorbike": "motorcycle", "cab": "auto"}
MODE_LIMIT_KM = {"walk": 35, "bicycle": 200, "motorbike": 500, "cab": 500}


def fetch(provider, url, *, ttl, allow_stale=True, method="GET", private=False, volatile=False, **kwargs):
    config = current_app.config
    key = hashlib.sha256(json.dumps([provider, url, method, kwargs], sort_keys=True).encode()).hexdigest()
    caching = config["CACHE_ENABLED"] and not private
    # Both routers use the same bounded memory cache.
    with (_locks["Valhalla"] if volatile else _locks[provider]):
        now = utc()
        memory = current_app.extensions["walking_provider_cache"] if volatile and config["CACHE_ENABLED"] else None
        if memory is not None:
            for expired in [key for key, entry in memory.items() if entry[0] <= now]:
                memory.pop(expired)
            found = memory.get(key)
            if found:
                memory.move_to_end(key)
                return found[1]
        cached = ApiCache.query.filter_by(cache_key=key).first() if caching else None
        backup = (cached.response_data, iso(cached.retrieved_at), True) if cached and cached.expires_at + timedelta(days=1) > now else None
        if cached and cached.expires_at > now:
            return cached.response_data, iso(cached.retrieved_at), False
        if caching:
            db.session.rollback()  # Release SQLite read transactions before provider I/O.
        for attempt in range(1 if provider in _single_attempt else 2):
            delay = _next[provider] - time.monotonic()
            if delay > 0:
                time.sleep(delay)
            _next[provider] = time.monotonic() + _interval[provider]
            try:
                response = requests.request(method, url, timeout=(3, 12), **kwargs)
                if provider == "OpenRouteService" and response.status_code in (400, 404):
                    code = response.json().get("error", {}).get("code")
                    if code in (2009, 2010):
                        raise ApiError("ROUTE_NOT_FOUND", "The pedestrian provider could not connect these points.", 422)
                    raise ApiError("PROVIDER_REJECTED", "The walking provider rejected this route request.", 502)
                if provider == "Valhalla" and response.status_code == 400:
                    code = response.json().get("error_code")
                    if code in (170, 171, 442):
                        raise ApiError("ROUTE_NOT_FOUND", "The routing provider could not connect these points for this travel mode.", 422)
                    if code in (150, 154, 157):
                        raise ApiError("OUTSIDE_RANGE", "The routing provider cannot process a trip this large.", 422)
                response.raise_for_status()
                payload = response.json()
                if provider == "Overpass" and payload.get("remark"):
                    raise ValueError("Incomplete Overpass response")
                stamp = utc()
                result = payload, iso(stamp), False
                if memory is not None:
                    memory[key] = (stamp + timedelta(seconds=ttl), result)
                    memory.move_to_end(key)
                    while len(memory) > 64:
                        memory.popitem(last=False)
                if caching:
                    values = dict(cache_key=key, provider=provider, response_data=payload,
                                  retrieved_at=stamp, expires_at=stamp + timedelta(seconds=ttl))
                    db.session.execute(insert(ApiCache).values(**values).on_conflict_do_update(
                        index_elements=["cache_key"], set_=values))
                    db.session.query(ApiCache).filter(ApiCache.expires_at < now - timedelta(days=1)).delete()
                    db.session.commit()
                return result
            except (requests.RequestException, ValueError, AttributeError):
                response_status = getattr(locals().get("response"), "status_code", None)
                if response_status in (400, 401, 403, 404, 406, 429):
                    break
                if attempt == 0 and provider not in _single_attempt:
                    time.sleep(.35)
        if backup and allow_stale:
            return backup
        current_app.logger.warning("%s request unavailable", provider)
        raise ApiError("PROVIDER_UNAVAILABLE", f"{provider} is temporarily unavailable.", 503)


def geocode(query=None, point=None, india=True):
    config = current_app.config
    if not config["GEOCODING_USER_AGENT"]:
        raise ApiError("GEOCODING_SETUP", "Geocoding needs an identifying user agent. You can enter coordinates or pick a point on the map.", 503)
    params = {"format": "jsonv2", "accept-language": "en"}
    endpoint = "search" if query else "reverse"
    if query:
        params.update(q=query, limit=6)
        if india:
            params.update(viewbox="68.1,37.1,97.4,6.7", bounded=0)
    else:
        params.update(lon=point[0], lat=point[1], zoom=17)
    data, _, _ = fetch("Nominatim", config["NOMINATIM_BASE_URL"].rstrip("/") + "/" + endpoint,
                       ttl=86400, params=params, private=point is not None,
                       headers={"User-Agent": config["GEOCODING_USER_AGENT"]})
    items = data if isinstance(data, list) else [data]
    return [dict(name=entry.get("name") or entry.get("display_name", "").split(",")[0],
                 address=entry.get("display_name", ""), coordinates=[float(entry["lon"]), float(entry["lat"])])
            for entry in items if "lon" in entry and "lat" in entry]


def directions(start, end):
    config = current_app.config
    if distance(start, end) > 35_000:
        raise ApiError("OUTSIDE_RANGE", "Choose points within 35 km for a walking analysis.", 422)
    if config["ORS_API_KEY"]:
        try:
            found = ors_directions(start, end)
            if found or not config["VALHALLA_URL"]:
                return found
        except ApiError as error:
            if not config["VALHALLA_URL"] or error.code == "ROUTE_NOT_FOUND":
                raise
    if config["VALHALLA_URL"]:
        return valhalla_directions(start, end)
    raise ApiError("ROUTING_SETUP", "Configure a pedestrian routing provider.", 503)


def ors_directions(start, end):
    config = current_app.config
    request_body = {"coordinates": [start, end], "instructions": False, "preference": "shortest"}
    options = dict(ttl=120, method="POST", private=True, volatile=True, allow_stale=False,
                   headers={"Authorization": config["ORS_API_KEY"]})
    url = config["ORS_BASE_URL"].rstrip("/") + "/v2/directions/foot-walking/geojson"
    baseline, _, _ = fetch("OpenRouteService", url, json=request_body, **options)
    features = baseline.get("features", [])
    try:
        data, _, _ = fetch("OpenRouteService", url, json={**request_body, "preference": "recommended",
                              "alternative_routes": {"target_count": 3, "share_factor": .75, "weight_factor": 1.6}}, **options)
        features = features + data.get("features", [])
    except ApiError:
        pass
    return [dict(geometry=item["geometry"], distance_m=item["properties"]["summary"]["distance"],
                 routing_source="OpenRouteService",
                 duration_s=item["properties"]["summary"]["duration"])
            for item in features if item.get("geometry", {}).get("type") == "LineString"
            and item.get("properties", {}).get("summary", {}).get("distance", 0) > 0]


def valhalla_directions(start, end, travel_mode="walk"):
    config = current_app.config
    if not config["VALHALLA_URL"]:
        raise ApiError("ROUTING_SETUP", "Configure Valhalla to route this travel mode.", 503)
    options = dict(locations=[dict(lon=lon, lat=lat) for lon, lat in (start, end)], costing=COSTING[travel_mode],
                   format="osrm", shape_format="geojson", directions_type="none", alternates=2)
    payload, _, _ = fetch("Valhalla", config["VALHALLA_URL"], ttl=120, private=True, volatile=True,
                          allow_stale=False, params={"json": json.dumps(options, separators=(",", ":"))},
                          headers={"X-Client-Id": config["ROUTING_CLIENT_ID"],
                                   "User-Agent": config["GEOCODING_USER_AGENT"]})
    return [dict(geometry=item["geometry"], distance_m=item["distance"], duration_s=item["duration"],
                 routing_source="Valhalla")
            for item in payload.get("routes", []) if isinstance(item.get("geometry"), dict)
            and item["geometry"].get("type") == "LineString" and item.get("distance", 0) > 0]


def overpass_query(points, radius=250, ways=True, context=True):
    from shapely.geometry import LineString

    if len(points) > 1:
        line = LineString(points).simplify(.00018)
        if len(line.coords) > 180 or sum(distance(a, b) for a, b in zip(points, points[1:])) > 40_000:
            raise ApiError("OUTSIDE_RANGE", "This corridor is too large for mapped indicator analysis.", 422)
        points = line.coords
    near = f"(around:{radius}," + ",".join(f"{lat:.4f},{lon:.4f}" for lon, lat in points) + ")"
    query = "[out:json][timeout:10][maxsize:33554432];"
    if ways:
        query += f'(way["highway"]{near};node["highway"="street_lamp"]{near};node["highway"="crossing"]{near};);out geom;'
    query += f'(nwr["amenity"~"^(hospital|clinic|police)$"]{near};nwr["healthcare"~"^(hospital|clinic)$"]{near};);out center;'
    if ways and context:
        neighbourhood = near.replace(f"(around:{radius},", "(around:80,", 1)
        query += (f'(nwr["shop"]["shop"!~"^(no|vacant|closed)$"]{neighbourhood};'
                  f'nwr["building"~"^(house|detached|semidetached_house|terrace|residential|apartments|bungalow|dormitory)$"]{neighbourhood};);out center;')
    return query


def osm_snapshot(query, private=False, point=None):
    config = current_app.config
    options = {"data": query}
    small = len(urlencode(options)) < 6200
    transport = dict(params=options) if small else dict(method="POST", data=options)
    in_india = point and 68 <= point[0] <= 98 and 6 <= point[1] <= 38
    regional = config["OVERPASS_INDIA_URL"] if in_india else None
    urls = dict.fromkeys(filter(None, (regional, config["OVERPASS_URL"], config["OVERPASS_FALLBACK_URL"])))
    cached = None
    for url in urls:
        try:
            result = fetch("Overpass", url, ttl=1800, private=private, **transport,
                           headers={"Accept": "application/json", "User-Agent": config["GEOCODING_USER_AGENT"]})
            if not result[2]:
                return result
            cached = cached or result
        except ApiError:
            continue
    if cached:
        return cached
    raise ApiError("PROVIDER_UNAVAILABLE", "OpenStreetMap corridor data is temporarily unavailable.", 503)


def overpass(points, radius=250, ways=True):
    data, stamp, stale = osm_snapshot(overpass_query(points, radius, ways), private=not ways, point=points[0])
    return data.get("elements", []), stamp, stale


def overpass_corridor(points):
    local = local_osm_snapshot(points)
    if snapshot_recent(local):
        return local
    try:
        data, stamp, stale = osm_snapshot(overpass_query(points), point=points[0])
    except ApiError:
        if local is not None:
            return local
        raise
    stale, observed = osm_observation(data, stale)
    if prefer_local(local, stale, observed):
        return local
    return data.get("elements", []), stamp, stale, observed


def osm_observation(data, stale):
    observed = data.get("osm3s", {}).get("timestamp_osm_base")
    if observed:
        try:
            stale = stale or utc() - instant(observed) > timedelta(days=2)
        except ApiError:
            observed = None
    return stale, observed


def snapshot_recent(snapshot):
    return (snapshot is not None and utc() - instant(snapshot[1]) <= timedelta(days=1)
            and utc() - instant(snapshot[3]) <= timedelta(days=2))


def prefer_local(local, stale, observed):
    if local is None or not stale:
        return False
    try:
        return not observed or instant(local[3]) >= instant(observed)
    except ApiError:
        return True


@lru_cache(maxsize=2)
def read_snapshot(path, modified):
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def local_place_catalog():
    from .mapping import point_of

    directory = Path(current_app.instance_path) / "public-data"
    places = {}
    for city in ("Bengaluru", "Davanagere"):
        path = directory / f"{city.lower()}-osm.json"
        try:
            data = read_snapshot(path, path.stat().st_mtime_ns)
            if utc() - instant(data["data_timestamp"]) > timedelta(days=30):
                continue
            elements = data["elements"]
            if not isinstance(elements, list):
                continue
        except (OSError, ValueError, TypeError, KeyError, ApiError):
            continue
        for item in elements:
            tags = item.get("tags", {})
            name = tags.get("name")
            shop = tags.get("shop")
            facility = tags.get("amenity") or tags.get("healthcare")
            if not name or (shop in (None, "no", "vacant", "closed") and facility not in ("hospital", "clinic", "police")):
                continue
            point = point_of(item)
            if point:
                key = (name.casefold(), city, tuple(point))
                places[key] = dict(name=name, address=city, coordinates=point, source="OpenStreetMap")
    return list(places.values())


def local_osm_snapshot(points):
    points = tuple(points)
    if not points:
        return None
    directory = Path(current_app.instance_path) / "public-data"
    for city in ("bengaluru", "davanagere"):
        snapshot = covered_snapshot(directory / f"{city}-osm.json", points)
        if snapshot is not None:
            return snapshot
    return None


def covered_snapshot(path, points):
    try:
        data = read_snapshot(path, path.stat().st_mtime_ns)
        south, west, north, east = data["bounds"]
        # Keep the full requested corridor inside the saved coverage area.
        if not all(west+.003 <= lon <= east-.003 and south+.003 <= lat <= north-.003 for lon,lat in points):
            return None
        observed = data["data_timestamp"]
        now = utc()
        source_age = now - instant(observed)
        if source_age > timedelta(days=30) or not isinstance(data["elements"], list):
            return None
        stale = (data.get("stale", False) or source_age > timedelta(days=2)
                 or now - instant(data["retrieved_at"]) > timedelta(days=1))
        return data["elements"], data["retrieved_at"], stale, observed
    except (OSError, ValueError, TypeError, KeyError, ApiError):
        return None


def overpass_route_shops(paths):
    from shapely import LineString
    from shapely.ops import substring

    local = local_osm_snapshot(point for path in paths for point in path)
    if snapshot_recent(local):
        return (*local,[False]*len(paths))
    clauses = []
    fallback = []
    sampled = []
    for points in paths:
        line = LineString(points).simplify(.00035)
        large = sum(distance(a, b) for a, b in zip(points, points[1:])) > 8_000 or len(line.coords) > 120
        sampled.append(large)
        if large:
            window = min(.004, line.length / 16)
            sections = [substring(line, max(0, at-window), min(line.length, at+window))
                        for at in (line.length * i / 7 for i in range(8))]
        else:
            sections = [line]
        for section in sections:
            coords = list(section.coords)
            if large and len(coords) > 7:
                coords = [section.interpolate(i/6, normalized=True).coords[0] for i in range(7)]
            path = ",".join(f"{lat:.5f},{lon:.5f}" for lon, lat in coords)
            clauses.append(f'nwr["shop"]["shop"!~"^(no|vacant|closed)$"](around:150,{path});')
        for i in range(6):
            lon, lat = line.interpolate(i/5, normalized=True).coords[0]
            fallback.append(f'nwr["shop"]["shop"!~"^(no|vacant|closed)$"](around:260,{lat:.5f},{lon:.5f});')
    def query(items):
        return "[out:json][timeout:10][maxsize:33554432];(" + "".join(items) + ");out center;"
    detailed = query(clauses)
    if len(urlencode({"data": detailed})) < 6200:
        try:
            data, stamp, stale = osm_snapshot(detailed, point=paths[0][0])
            stale, observed = osm_observation(data, stale)
            if prefer_local(local, stale, observed):
                return (*local,[False]*len(paths))
            return data["elements"], stamp, stale, observed, sampled
        except ApiError:
            pass
    try:
        data, stamp, stale = osm_snapshot(query(fallback), point=paths[0][0])
    except ApiError:
        if local is not None:
            return (*local,[False]*len(paths))
        raise
    stale, observed = osm_observation(data, stale)
    if prefer_local(local, stale, observed):
        return (*local,[False]*len(paths))
    return data["elements"], stamp, stale, observed, [True] * len(paths)


def weather(point, departure):
    names = ("temperature_2m", "precipitation", "wind_speed_10m", "weather_code")
    params = dict(latitude=round(point[1], 2), longitude=round(point[0], 2), timezone="GMT",
                  current=",".join(names), hourly=",".join((*names, "visibility")),
                  forecast_days=7)
    config = current_app.config
    if config["WEATHER_API_KEY"]:
        params["apikey"] = config["WEATHER_API_KEY"]
    data, stamp, stale = fetch("Open-Meteo", config["WEATHER_BASE_URL"], ttl=900, params=params)
    hourly = data.get("hourly", {})
    now = data.get("current", {})
    target = (departure or utc()).isoformat(timespec="hours") + ":00"
    hours = hourly.get("time", [])
    index = hours.index(target) if target in hours else None
    def hourly_value(key):
        values = hourly.get(key, [])
        return values[index] if index is not None and len(values) > index else None
    values = {key: hourly_value(key) if departure else now.get(key) for key in names}
    values["visibility"] = hourly_value("visibility")
    if any(not isinstance(values[key], (int, float)) or not isfinite(values[key]) for key in names):
        return indicator("weather", explanation="Weather for this departure is unavailable.")
    temperature, rain, wind, code, visibility = values.values()
    penalty = min(45, rain * 14) + max(0, wind - 18) * 1.05 + max(0, temperature - 32) * 2 + max(0, 8 - temperature)
    if visibility is not None:
        penalty += max(0, 1 - visibility / 1500) * 20
    if code in (95, 96, 99):
        penalty += 28
    moment = target if departure else now.get("time")
    return indicator("weather", 100 - penalty, 1, .45 if stale else .8, "Open-Meteo",
                     "forecast" if departure else "current_api_data", moment + "Z" if moment else None, stamp,
                     "stale" if stale else None,
                     "Shared area weather across alternatives. Visibility is an hourly model estimate.", values=values)

