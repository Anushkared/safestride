import hashlib
import json
from concurrent.futures import ThreadPoolExecutor

from flask import current_app
from shapely import LineString, transform

from ..config import ALGORITHM_VERSION
from ..models import iso, utc
from ..validation import ApiError, distance
from . import davanagere, demo, providers
from .local_network import local_candidates
from .mapping import Corridor, facilities_near, historical, project
from .place_csv import downloaded_places
from .route_context import melbourne_context, melbourne_sources, neighbourhood, police_context, police_records
from .safety import indicator, rank, score


def in_context(app, task, *args):
    with app.app_context():
        try:
            return task(*args)
        except ApiError:
            return None


def distinct(candidates):
    unique = []
    for candidate in sorted(candidates, key=lambda r: r["distance_m"]):
        coords = candidate["geometry"]["coordinates"]
        if len(coords) < 2:
            continue
        line = LineString(coords)
        if line.length <= 0:
            continue
        if any(line.intersection(existing.buffer(.00009)).length / line.length > .88
               and existing.intersection(line.buffer(.00009)).length / existing.length > .88 for existing, _ in unique):
            continue
        unique.append((line, candidate))
        if len(unique) == 3:
            break
    return [item for _, item in unique]


def route_mapping(shared, points):
    if shared is not None and not shared[2]:
        return shared
    local = providers.local_osm_snapshot(points)
    if shared is None or providers.prefer_local(local, shared[2], shared[3]):
        return local
    return shared


def mapped_context(route_map, points, radius, shops_only=False, sampled=False, lamp_count=0):
    osm = neighbourhood(route_map[0], points, *route_map[1:4], radius=radius,
                        sampled=sampled, shops_only=shops_only) if route_map is not None else None
    if lamp_count and osm and osm["shops"]:
        return osm, None
    shops, lamps = downloaded_places(points, radius)
    if shops and (osm is None or not osm["shops"]):
        if osm is not None and osm["residential_buildings"] is not None:
            shops["residential_buildings"] = osm["residential_buildings"]
            shops["residential_snapshot"] = {key: osm[key] for key in ("observed_at", "retrieved_at", "stale")}
        osm = shops
    return osm, lamps if not lamp_count else None


def live_candidates(start, end, departure, preferences):
    local = local_candidates(current_app.config["LOCAL_NETWORK_GEOJSON"], start, end, preferences)
    candidates = distinct(local or providers.directions(start, end))
    if not candidates:
        raise ApiError("ROUTE_NOT_FOUND", "No walking routes were returned for these locations.", 422)
    app = current_app._get_current_object()
    mid = [(a + b) / 2 for a, b in zip(start, end)]
    # Walk each geometry forward and back so a single Overpass corridor covers all alternatives.
    corridor_points = list(candidates[0]["geometry"]["coordinates"])
    for i, candidate in enumerate(candidates[1:]):
        points = list(candidate["geometry"]["coordinates"])
        corridor_points = corridor_points + (points[::-1] if i % 2 == 0 else points)
    with ThreadPoolExecutor(max_workers=4) as executor:
        osm = executor.submit(in_context, app, providers.overpass_corridor, corridor_points)
        forecast = executor.submit(in_context, app, providers.weather, mid, departure)
        counts = executor.submit(in_context, app, melbourne_sources, mid)
        reports = executor.submit(in_context, app, police_records, corridor_points)
        mapped = osm.result()
        weather = forecast.result()
        footfall = counts.result()
        incidents = reports.result()
    shared_corridor = Corridor(mapped[0], mid, mapped[1], mapped[2], observed_at=mapped[3]) if mapped is not None else None
    for route in candidates:
        points = route["geometry"]["coordinates"]
        route_map = route_mapping(mapped, points)
        corridor = shared_corridor if route_map is mapped else Corridor(
            route_map[0], mid, route_map[1], route_map[2], observed_at=route_map[3])
        evidence, segments, lamps = corridor.analyse(points) if corridor is not None else ({}, [], [])
        evidence["weather"] = weather or indicator("weather", explanation="The weather service is unavailable.")
        sensor_counts = next((context for rows in footfall or [] if (context := melbourne_context(points, rows))), None)
        osm, lamp_inventory = mapped_context(route_map, points, 60, lamp_count=len(lamps))
        route.update(evidence=evidence, segments=segments, lamps=lamps,
                     facilities=facilities_near(route_map[0], points) if route_map is not None else [],
                     route_context=dict(osm=osm, lamp_inventory=lamp_inventory,
                                        directory_shops=davanagere.shops_near(points, 60),
                                        footfall=sensor_counts,
                                        incident_reports=police_context(points, incidents)))
        if corridor is None:
            route["segments"] = [dict(coordinates=points, lighting="unknown", coverage=False, length_m=route["distance_m"])]
            route["evidence"]["lighting"] = indicator("lighting", unknown_m=round(route["distance_m"]),
                                                     lit_m=0, unlit_m=0, explanation="Mapped lighting is unavailable.")
        line = LineString(points)
        projection = project(mid[1])
        history = historical(transform(line, projection, interleaved=False), line.bounds, projection)
        if history:
            route["evidence"]["incidents"] = history
        if local:
            route["routing_source"] = "Local pedestrian network"
            local_evidence = route.pop("local_evidence")
            local_segments = route.pop("local_segments")
            if corridor is None or local_evidence["lighting"]["coverage"] >= route["evidence"]["lighting"]["coverage"]:
                route["segments"] = local_segments
                route["evidence"]["lighting"] = local_evidence["lighting"]
            if ("infrastructure" in local_evidence and
                local_evidence["infrastructure"]["coverage"] >= route["evidence"].get("infrastructure", {}).get("coverage", 0)):
                route["evidence"]["infrastructure"] = local_evidence["infrastructure"]
    return candidates, "graph_weighted" if local else "provider_candidate_ranking"


def road_routes(origin, destination, travel_mode):
    candidates = distinct(providers.valhalla_directions(origin["coordinates"], destination["coordinates"], travel_mode))
    if not candidates:
        raise ApiError("ROUTE_NOT_FOUND", "No routes were returned for this travel mode.", 422)
    candidates.sort(key=lambda route: (route["duration_s"], route["distance_m"]))
    paths = [route["geometry"]["coordinates"] for route in candidates]
    mapped = in_context(current_app._get_current_object(), providers.overpass_route_shops, paths)
    timestamp = iso(utc())
    for index, route in enumerate(candidates):
        route_map = route_mapping(mapped, paths[index])
        osm, lamp_inventory = mapped_context(route_map, paths[index], 150, shops_only=True,
                                             sampled=route_map is mapped and mapped is not None and mapped[4][index])
        identifier = hashlib.sha256(json.dumps([travel_mode,route["geometry"]],sort_keys=True).encode()).hexdigest()[:24]
        route.update(id=identifier, travel_mode=travel_mode, distance_km=round(route["distance_m"]/1000,2),
                     additional_time_s=round(route["duration_s"]-candidates[0]["duration_s"]),
                     labels=["Quickest of returned routes"] if index == 0 else [], analysis_timestamp=timestamp,
                     observed_score=None, ranking_score=None, confidence=0, data_coverage=0, indicators=[],
                     classification="", favourable=[], warnings=[], segments=[], lamps=[], facilities=[],
                     route_context=dict(osm=osm, lamp_inventory=lamp_inventory, footfall=None, incident_reports=None,
                                        directory_shops=davanagere.shops_near(paths[index], 150)))
    return dict(routes=candidates, origin=origin, destination=destination, mode="real", travel_mode=travel_mode,
                strategy="road_routing", eligible_count=len(candidates), comparison=None)


def analyse(origin, destination, preferences, departure, travel_mode="walk"):
    start, end = origin["coordinates"], destination["coordinates"]
    if distance(start, end) < 8:
        raise ApiError("IDENTICAL_LOCATIONS", "Choose two different points at least 8 m apart.")
    if abs(start[0]-end[0]) > 180:
        raise ApiError("OUTSIDE_RANGE", "Cross-antimeridian corridor analysis is unavailable.", 422)
    limit = providers.MODE_LIMIT_KM[travel_mode]
    if distance(start, end) > limit*1000:
        raise ApiError("OUTSIDE_RANGE", f"Choose points within {limit} km for this travel mode.", 422)
    night, preference, detour = (preferences[k] for k in ("night_mode", "safety_preference", "max_detour"))
    synthetic = current_app.config["DEMO_MODE"]
    if travel_mode != "walk":
        if synthetic:
            raise ApiError("LIVE_MODE_REQUIRED", "Bicycle, motorbike and cab routing require live mode.", 422)
        return road_routes(origin, destination, travel_mode)
    if synthetic:
        candidates, strategy = demo.routes(start, end, preference, detour, night), "graph_weighted"
    else:
        candidates, strategy = live_candidates(start, end, departure, preferences)
    for route in candidates:
        route["id"] = hashlib.sha256(json.dumps(route["geometry"], sort_keys=True).encode()).hexdigest()[:24]
        route["distance_km"] = round(route["distance_m"] / 1000, 2)
        if synthetic:
            route["evidence"]["weather"] = demo.sample("weather", 92, "Synthetic weather shared across routes.",
                                                        values=dict(temperature_2m=23, precipitation=0, wind_speed_10m=8))
            elements = [dict(type="node", lon=f["coordinates"][0], lat=f["coordinates"][1],
                             tags=dict(name=f["name"], amenity=f["kind"])) for f in demo.FACILITIES]
            route["facilities"] = facilities_near(elements, route["geometry"]["coordinates"])
            route["lamps"], demo_samples = demo.route_samples(route)
            route["evidence"]["lighting"]["lamp_count"] = len(route["lamps"])
            osm = neighbourhood(demo.SHOPS, route["geometry"]["coordinates"], iso(utc()), False, shops_only=True)
            route["route_context"] = dict(osm=dict(osm,source="Illustrative shop fixtures"), footfall=None,
                                          incident_reports=None, demonstration=demo_samples)
        measurements = score(route.pop("evidence"), night, current_app.config)
        warnings = []
        lighting = measurements["indicators"][0]
        if lighting["coverage"] < .65:
            warnings.append("Lighting is unknown for a substantial part of this route.")
        if lighting.get("unlit_m", 0):
            warnings.append(f'{lighting["unlit_m"]} m of this route have mapped unlit tags.')
        if measurements["indicators"][1]["score"] is None:
            warnings.append("Verified street-level incident data is unavailable for scoring.")
        if night:
            warnings.append("Night analysis uses mapped lighting. Lighting may change or be out of service.")
        if strategy == "graph_weighted" and len(candidates) == 1:
            warnings.append("The walking graph returned one path within your detour limit.")
        if strategy == "graph_weighted" and not synthetic:
            warnings.append("The route starts and ends at nearby network nodes. Check access to those points.")
        route.update(measurements, warnings=warnings, labels=[], algorithm_version=ALGORITHM_VERSION,
                     data_sources=sorted({f["source"] for f in measurements["indicators"] if f["source"]}),
                     favourable=[f["name"] for f in measurements["indicators"] if f["score"] is not None and f["score"] >= 75])
    ordered, comparison, eligible = rank(candidates, preference, detour, current_app.config["MODERATE_CONFIDENCE"])
    return dict(routes=ordered, comparison=comparison, eligible_count=eligible, origin=origin, destination=destination,
                preferences=dict(preferences), mode="demo" if synthetic else "real",
                strategy=strategy, travel_mode=travel_mode)

