"""Read downloaded OpenStreetMap point records for route context."""
import csv
from datetime import timedelta
from functools import lru_cache
from pathlib import Path

from flask import current_app

from ..models import utc
from ..validation import ApiError, coordinates, instant
from .route_context import neighbourhood, route_distance

SOURCE = "OpenStreetMap contributors"
LICENCE = "https://www.openstreetmap.org/copyright"
FIELDS = ("kind", "osm_type", "osm_id", "latitude", "longitude", "name", "category",
          "opening_hours", "observed_at", "retrieved_at", "source", "licence")


@lru_cache(maxsize=4)
def read_places(path, modified):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream)
        if not set(FIELDS).issubset(rows.fieldnames or ()):
            raise ValueError("Unexpected place CSV headers")
        places = {}
        dates = set()
        for row in rows:
            point = coordinates([row["longitude"], row["latitude"]])
            kind = row["kind"]
            if (kind not in ("shop", "street_lamp") or row["source"] != SOURCE or row["licence"] != LICENCE
                or row["osm_type"] not in ("node", "way", "relation") or int(row["osm_id"]) <= 0):
                raise ValueError("Invalid place record")
            dates.add((row["observed_at"], row["retrieved_at"]))
            if kind == "shop":
                if row["category"] in ("", "no", "vacant", "closed"):
                    raise ValueError("Invalid shop category")
                tags = dict(shop=row["category"], name=row["name"], opening_hours=row["opening_hours"])
            else:
                tags = dict(highway="street_lamp")
            key = row["osm_type"], int(row["osm_id"])
            places[key] = dict(type=key[0], id=key[1], lon=point[0], lat=point[1], tags=tags)
        if len(dates) != 1:
            raise ValueError("Expected one dated place snapshot")
        observed, retrieved = dates.pop()
        if instant(observed) > instant(retrieved):
            raise ValueError("Invalid place snapshot dates")
        return tuple(places.values()), observed, retrieved


def downloaded_places(points, shop_radius):
    """Return positive matches only. An extract's gaps don't establish a zero."""
    directory = Path(current_app.instance_path) / "public-data"
    longitudes, latitudes = zip(*points)
    west, east = min(longitudes), max(longitudes)
    south, north = min(latitudes), max(latitudes)
    nearby = route_distance(points)
    for city in ("bengaluru", "davanagere"):
        path = directory / f"{city}-places.csv"
        try:
            places, observed, retrieved = read_places(path, path.stat().st_mtime_ns)
            if utc() - instant(observed) > timedelta(days=30) or instant(retrieved) > utc():
                continue
        except (OSError, ValueError, TypeError, KeyError, ApiError, csv.Error):
            continue
        candidates = [place for place in places if west-.003 <= place["lon"] <= east+.003
                      and south-.003 <= place["lat"] <= north+.003]
        stale = utc() - instant(observed) > timedelta(days=2) or utc() - instant(retrieved) > timedelta(days=1)
        shops = neighbourhood(candidates, points, retrieved, stale, observed, radius=shop_radius, shops_only=True)
        lamps = [[place["lon"], place["lat"]] for place in candidates if place["tags"].get("highway") == "street_lamp"
                 and nearby([place["lon"], place["lat"]]) <= 20]
        if shops["shops"] or lamps:
            lighting = dict(count=len(lamps), markers=lamps[:80], radius_m=20, observed_at=observed, retrieved_at=retrieved, stale=stale,
                            source=SOURCE, source_url=LICENCE) if lamps else None
            return dict(shops, downloaded=True) if shops["shops"] else None, lighting
    return None, None
