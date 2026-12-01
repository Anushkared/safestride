import hashlib
import json
import threading
import time
from datetime import timedelta
from math import isfinite

import requests
from flask import current_app
from sqlalchemy.dialects.sqlite import insert

from ..models import ApiCache, db, iso, utc
from ..validation import ApiError, distance
from .safety import indicator

_locks = {name: threading.Lock() for name in ("Nominatim", "Overpass", "OpenRouteService", "Open-Meteo")}
_next = {name: 0 for name in _locks}
_interval = {"Nominatim": 1.1, "Overpass": 1, "OpenRouteService": .5, "Open-Meteo": .2}


def fetch(provider, url, *, ttl, allow_stale=True, method="GET", private=False, volatile=False, **kwargs):
    config = current_app.config
    key = hashlib.sha256(json.dumps([provider, url, method, kwargs], sort_keys=True).encode()).hexdigest()
    caching = config["CACHE_ENABLED"] and not private
    with _locks[provider]:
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
        for attempt in range(1 if provider == "Nominatim" else 2):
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
                if response_status in (400, 401, 403, 404, 429):
                    break
                if attempt == 0 and provider != "Nominatim":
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
    if not config["ORS_API_KEY"]:
        raise ApiError("ROUTING_SETUP", "Add an OpenRouteService key for live walking routes.", 503)
    if distance(start, end) > 35_000:
        raise ApiError("OUTSIDE_RANGE", "Choose points within 35 km for a walking analysis.", 422)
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
                 duration_s=item["properties"]["summary"]["duration"])
            for item in features if item.get("geometry", {}).get("type") == "LineString"
            and item.get("properties", {}).get("summary", {}).get("distance", 0) > 0]


def overpass(points, radius=250, ways=True):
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
    config = current_app.config
    data, stamp, stale = fetch("Overpass", config["OVERPASS_URL"], ttl=86400, method="POST",
                               data={"data": query}, private=not ways, headers={"Accept": "application/json",
                               "User-Agent": config["GEOCODING_USER_AGENT"] or "SafeStride/1.0"})
    return data.get("elements", []), stamp, stale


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

