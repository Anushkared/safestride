from math import cos, radians

from shapely import LineString, Point, STRtree, transform
from shapely.ops import substring

from ..models import HistoricalIncidents, iso, utc
from .safety import indicator


def project(lat):
    scale = max(.01, cos(radians(lat))) * 111_195
    return lambda x, y: (x * scale, y * 111_195)


def point_of(item):
    node = item if "lat" in item else item.get("center", {})
    return [node["lon"], node["lat"]] if "lat" in node else None


def facility_points(elements):
    results = []
    for item in elements:
        tags = item.get("tags", {})
        kind = tags.get("amenity") or tags.get("healthcare")
        coords = point_of(item)
        if kind in ("hospital", "police", "clinic") and coords:
            results.append(dict(name=tags.get("name") or kind.title(), kind=kind, coordinates=coords))
    return results


def facilities_near(elements, points, radius=250):
    project_point = project(points[0][1])
    geometry = Point(points[0]) if len(points) == 1 else LineString(points)
    route = transform(geometry, project_point, interleaved=False)
    matches = []
    for facility in facility_points(elements):
        metres = route.distance(Point(project_point(*facility["coordinates"])))
        if metres <= radius:
            matches.append(dict(facility, proximity_m=round(metres)))
    return sorted(matches, key=lambda item: item["proximity_m"])[:20]


def walkable(tags):
    highway = tags.get("highway")
    if tags.get("foot") in ("no", "private", "use_sidepath", "destination", "customers", "permit") or "foot:conditional" in tags:
        return False
    if highway in ("motorway", "motorway_link", "trunk_link", "construction", "proposed", "raceway", "bus_guideway"):
        return False
    if tags.get("foot") in ("yes", "designated", "permissive"):
        return True
    return "access:conditional" not in tags and tags.get("access") not in ("no", "private", "customers", "destination", "permit") and highway in {
        "pedestrian", "footway", "path", "living_street", "residential", "service", "steps", "track",
        "tertiary", "secondary", "primary", "unclassified"}


def infrastructure(tags):
    highway, sidewalk = tags.get("highway"), tags.get("sidewalk")
    if not walkable(tags):
        return None
    if highway == "steps":
        return 38
    if highway in ("footway", "pedestrian", "path") or tags.get("foot") == "designated":
        base = 90
    elif sidewalk in ("yes", "both", "left", "right") or any(tags.get(f"sidewalk:{s}") == "yes" for s in ("both", "left", "right")):
        base = 78
    elif sidewalk in ("no", "none"):
        base = 32
    elif highway in ("living_street", "residential", "service", "tertiary", "secondary", "primary"):
        base = 52 if highway in ("living_street", "residential", "service") else 37
    else:
        return None
    return base - (15 if tags.get("surface") in ("sand", "mud", "ground", "unpaved", "gravel") else 0)


class Corridor:
    def __init__(self, elements, center, stamp, stale, observed_at=None):
        self.elements = elements
        self.project = project(center[1])
        self.stamp = stamp
        self.stale = stale
        self.observed_at = observed_at
        ways = []
        self.tags = []
        self.lamps = []
        self.crossings = []
        for item in elements:
            tags = item.get("tags", {})
            if tags.get("highway") == "street_lamp" and point_of(item):
                self.lamps.append(point_of(item))
            if tags.get("highway") == "crossing" and point_of(item):
                self.crossings.append(point_of(item))
            if item["type"] == "way" and tags.get("highway") and len(item.get("geometry", [])) > 1:
                if not walkable(tags):
                    continue
                ways.append(LineString([self.project(p["lon"], p["lat"]) for p in item["geometry"]]))
                self.tags.append(tags)
        self.ways = ways
        self.tree = STRtree(ways)
        self.facilities = facility_points(elements)
        self.facility_geometry = [Point(self.project(*facility["coordinates"])) for facility in self.facilities]

    def mapped(self, key, value, coverage, reliability, explanation, proxy=False, **details):
        return indicator(key, value, coverage, reliability * (.6 if self.stale else 1), "OpenStreetMap via Overpass",
                         "estimated_proxy" if proxy else "mapped_data", retrieved_at=self.stamp, observed_at=self.observed_at,
                         status="stale" if self.stale else "estimated" if proxy else None, explanation=explanation, **details)

    def analyse(self, coords):
        route = LineString(coords)
        metric = transform(route, self.project, interleaved=False)
        lon_scale = self.project(1, 0)[0]
        total = metric.length
        lit = dict(lit=0., unlit=0., unknown=0.)
        infra_sum = infra_length = facility_sum = facility_length = steps_m = 0.
        segments = []
        for start in range(0, int(total) + 1, 24):
            part = substring(metric, start, min(start + 24, total))
            if part.length < .01:
                continue
            points = [part.interpolate(i, normalized=True) for i in (.2, .5, .8)]
            nearest = self.tree.query(points[1].buffer(14))
            matches = sorted(((max(self.ways[i].distance(p) for p in points), int(i)) for i in nearest))
            tags = {}
            if matches and matches[0][0] <= 11:
                close = [self.tags[i] for offset, i in matches if offset <= matches[0][0] + 2]
                tags = close[0] if len(close) == 1 else {
                    key: value for key, value in close[0].items() if all(t.get(key) == value for t in close)}
            tag = tags.get("lit")
            lighting = {"yes": "lit", "no": "unlit"}.get(tag, "unknown")
            lit[lighting] += part.length
            infrastructure_score = infrastructure(tags)
            if infrastructure_score is not None:
                infra_sum += infrastructure_score * part.length
                infra_length += part.length
            if tags.get("highway") == "steps":
                steps_m += part.length
            near = min((item.distance(points[1]) for item in self.facility_geometry), default=float("inf"))
            if near <= 250:
                facility_length += part.length
                facility_sum += (100 - near / 4) * part.length
            if segments and segments[-1]["lighting"] == lighting and segments[-1]["infrastructure_score"] == infrastructure_score:
                segments[-1]["coordinates"].extend([[x / lon_scale, y / 111195] for x, y in list(part.coords)[1:]])
                segments[-1]["length_m"] += part.length
            else:
                segments.append(dict(coordinates=[[x / lon_scale, y / 111195] for x, y in part.coords],
                                     lighting=lighting, length_m=part.length, coverage=lighting != "unknown",
                                     infrastructure_score=infrastructure_score))
        known = lit["lit"] + lit["unlit"]
        lamps = [p for p in self.lamps if metric.distance(Point(self.project(*p))) <= 20][:80]
        crossings = sum(metric.distance(Point(self.project(*p))) <= 15 for p in self.crossings)
        evidence = dict(
            lighting=self.mapped("lighting", 100 * lit["lit"] / known if known else None, known / total, .87,
                                 "Matched mapped lighting tags. Nearby lamps do not indicate operational status.",
                                 lit_m=round(lit["lit"]), unlit_m=round(lit["unlit"]), unknown_m=round(lit["unknown"]), lamp_count=len(lamps)),
            infrastructure=self.mapped("infrastructure", infra_sum / infra_length if infra_length else None,
                                        infra_length / total, .76, "Matched access, sidewalk, path, crossing and surface tags. Road class may be used as a proxy.",
                                        proxy=True, crossing_count=crossings, steps_m=round(steps_m)),
            facilities=self.mapped("facilities", facility_sum / facility_length if facility_length else None,
                                   facility_length / total, .74,
                                   "Mapped facilities within 250 m, measured in a straight line. Availability is unverified."),
        )
        return evidence, segments, lamps


def historical(metric, bounds, projection):
    west, south, east, north = bounds
    lon_margin = 75 / (projection(1, 0)[0])
    lat_margin = 75 / 111_195
    rows = HistoricalIncidents.query.filter(HistoricalIncidents.verification_status == "verified",
        HistoricalIncidents.longitude.between(west - lon_margin, east + lon_margin),
        HistoricalIncidents.latitude.between(south - lat_margin, north + lat_margin),
        HistoricalIncidents.incident_timestamp <= utc()).order_by(HistoricalIncidents.incident_timestamp.desc()).limit(500)
    hits = [item for item in rows if metric.distance(Point(projection(item.longitude, item.latitude))) <= 75]
    if not hits:
        return None
    age_weight = sum(.5 ** ((utc() - item.incident_timestamp).days / 180) for item in hits)
    sources = ", ".join(sorted({item.source for item in hits}))[:500]
    return indicator("incidents", 100 - min(100, 18 * age_weight), .25, .65, sources, "historical_data",
                     observed_at=iso(max(item.incident_timestamp for item in hits)), retrieved_at=iso(utc()),
                     explanation="Verified imported records within 75 m, with a 180-day half-life. Dataset completeness is unknown.")

