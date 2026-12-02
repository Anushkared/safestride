import time
from datetime import timedelta

from flask import Blueprint, current_app, g, jsonify, request
from sqlalchemy.dialects.sqlite import insert

from .accounts import authenticate, create_account, sign_out
from .config import ALGORITHM_VERSION, DAY, DEFAULT_PREF, NAMES, NIGHT, REPORT_CATEGORIES
from .models import (CommunityReports, RouteAnalysis, SavedRoutes, SearchHistory,
                     UserPreferences, db, iso, utc)
from .services import davanagere, demo, providers, routes
from .services.mapping import facilities_near
from .validation import ApiError, boolean, coordinates, departure, label, number, place

api = Blueprint("api", __name__, url_prefix="/api")


def ok(data, status=200, warnings=None):
    return jsonify(success=True, data=data, warnings=warnings or [], timestamp=iso(utc())), status


def body():
    value = request.get_json()
    if not isinstance(value, dict):
        raise ApiError("INVALID_INPUT", "Supply a JSON object.")
    return value


def mode():
    return "demo" if current_app.config["DEMO_MODE"] else "real"


def mine(model):
    return model.query.filter_by(session_id=g.data_scope)


def query_point():
    return coordinates([request.args.get("lon"), request.args.get("lat")])


def preferences():
    row = mine(UserPreferences).first()
    return {key: getattr(row, key) for key in DEFAULT_PREF} if row else dict(DEFAULT_PREF)


def validate_prefs(settings, updates):
    if not isinstance(updates, dict) or set(updates) - set(DEFAULT_PREF):
        raise ApiError("INVALID_PREFERENCES", "Unrecognised preferences.")
    result = dict(settings)
    for key, value in updates.items():
        if key in ("night_mode", "history_enabled"):
            result[key] = boolean(value, key)
        elif key == "safety_preference":
            result[key] = number(value, key, 0, 1)
        elif key == "max_detour":
            result[key] = number(value, key, 0, 100)
        elif key == "trusted_contact":
            result[key] = label(value, "trusted contact label", 80, required=False)
        elif (key == "theme" and value in ("light", "dark")) or (key == "map_theme" and value in ("standard", "muted")):
            result[key] = value
        else:
            raise ApiError("INVALID_PREFERENCES", "Choose a supported theme.")
    return result


@api.get("/health")
def health():
    from sqlalchemy import text
    db.session.execute(text("SELECT 1"))
    return ok(dict(status="ok", mode=mode(), demo_places=demo.PLACES if mode() == "demo" else [],
                   report_categories=REPORT_CATEGORIES))


@api.get("/account")
def account_status():
    return ok({"email": g.account.email} if g.account else None)


@api.post("/account/register")
def register_account():
    return ok(create_account(body()), 201)


@api.post("/account/login")
def login_account():
    return ok(authenticate(body()))


@api.post("/account/logout")
def logout_account():
    sign_out()
    return ok(None)


@api.get("/locations/search")
def search():
    query = label(request.args.get("q"), "search", 160)
    if len(query) < 2:
        raise ApiError("INVALID_SEARCH", "Enter at least two characters.")
    if mode() == "demo":
        return ok([p for p in demo.PLACES if query.casefold() in (p["name"] + p["address"]).casefold()])
    return ok(providers.geocode(query=query, india=request.args.get("india", "true") != "false"))


@api.get("/locations/catalog")
def location_catalog():
    return ok(demo.PLACES if mode() == "demo" else providers.local_place_catalog())


@api.get("/datasets/davanagere")
def davanagere_directory():
    return ok(davanagere.directory())


@api.get("/locations/reverse")
def reverse():
    point = query_point()
    if mode() == "demo":
        return ok(next((p for p in demo.PLACES if p["coordinates"] == point), None))
    candidates = providers.geocode(point=point)
    return ok({**candidates[0], "coordinates": point} if candidates else None)


def remember(result):
    snapshots, lock = current_app.extensions["route_snapshots"]
    now = time.monotonic()
    with lock:
        for route in result["routes"]:
            key = (g.data_scope, route["id"])
            snapshots[key] = (now, result["origin"], result["destination"], route)
            snapshots.move_to_end(key)
        while snapshots and (len(snapshots) > 200 or next(iter(snapshots.values()))[0] < now - 1200):
            snapshots.popitem(last=False)


@api.post("/routes")
@api.post("/routes/analyze")
@api.post("/routes/compare")
@api.post("/routes/optimize")
def analyse():
    value = body()
    origin, destination = place(value.get("origin")), place(value.get("destination"))
    saved_prefs = preferences()
    settings = validate_prefs(saved_prefs, value.get("preferences", {}))
    db.session.rollback()
    travel_mode = value.get("travel_mode", "walk")
    if not isinstance(travel_mode, str) or travel_mode not in providers.COSTING:
        raise ApiError("INVALID_TRAVEL_MODE", "Choose Walk, Bicycle, Motorbike or Cab.")
    result = routes.analyse(origin, destination, settings, departure(value.get("departure")), travel_mode)
    result["preferences"] = {key: settings[key] for key in ("night_mode", "safety_preference", "max_detour")}
    for route in result["routes"]:
        values = {k: route[k] for k in ("observed_score", "ranking_score", "confidence", "data_coverage")}
        values.update(session_id=g.data_scope, route_id=route["id"], indicator_breakdown=route["indicators"],
                      algorithm_version=ALGORITHM_VERSION, analysis_timestamp=utc())
        db.session.execute(insert(RouteAnalysis).values(**values).on_conflict_do_update(
            index_elements=["session_id", "route_id"], set_=values))
    db.session.query(RouteAnalysis).filter(RouteAnalysis.analysis_timestamp < utc() - timedelta(days=1)).delete()
    persisted = mine(UserPreferences).first()
    if persisted and persisted.history_enabled and request.path == "/api/routes":
        newest = mine(SearchHistory).filter_by(mode=mode()).order_by(SearchHistory.id.desc()).first()
        if not newest or newest.origin_coordinates != origin["coordinates"] or newest.destination_coordinates != destination["coordinates"]:
            db.session.add(SearchHistory(session_id=g.data_scope, mode=mode(), origin_name=origin["name"], origin_coordinates=origin["coordinates"],
                                         destination_name=destination["name"], destination_coordinates=destination["coordinates"]))
            rows = mine(SearchHistory).order_by(SearchHistory.id.desc()).offset(30).all()
            for row in rows:
                db.session.delete(row)
    db.session.commit()
    remember(result)
    return ok(result)


@api.get("/safety/weights")
def weights():
    return ok(dict(default=DAY, night=NIGHT, algorithm_version=ALGORITHM_VERSION))


@api.get("/safety/indicators")
def indicators():
    return ok(NAMES)


@api.get("/facilities/nearby")
def facilities():
    point = query_point()
    radius = int(number(request.args.get("radius", 650), "Radius", 50, 1500))
    if mode() == "demo":
        elements, stamp, stale = [dict(type="node", lon=f["coordinates"][0], lat=f["coordinates"][1],
            tags=dict(name=f["name"], amenity=f["kind"])) for f in demo.FACILITIES], iso(utc()), False
    else:
        elements, stamp, stale = providers.overpass([point], radius, False)
    return ok(dict(facilities=facilities_near(elements, [point], radius), retrieved_at=stamp, stale=stale, mode=mode()))


@api.get("/weather")
def weather():
    point = query_point()
    time = departure(request.args.get("departure"))
    if mode() == "demo":
        return ok(demo.sample("weather", 92, "Synthetic weather.", values=dict(temperature_2m=23, precipitation=0, wind_speed_10m=8)))
    return ok(providers.weather(point, time))


@api.route("/preferences", methods=["GET", "PUT"])
def manage_preferences():
    if request.method == "GET":
        return ok(preferences())
    changes = body()
    result = validate_prefs(DEFAULT_PREF, changes)
    updated_at = utc()
    values = dict(result, session_id=g.data_scope, updated_at=updated_at)
    updated = {key: result[key] for key in changes}
    db.session.execute(insert(UserPreferences).values(**values).on_conflict_do_update(
        index_elements=["session_id"], set_=dict(updated, updated_at=updated_at)))
    db.session.commit()
    return ok(preferences())


@api.route("/history", methods=["GET", "DELETE"])
def history():
    rows = mine(SearchHistory)
    if request.method == "DELETE":
        rows.delete()
        db.session.commit()
        return ok(dict(deleted=True))
    return ok([dict(id=row.id, origin=dict(name=row.origin_name, coordinates=row.origin_coordinates),
                    destination=dict(name=row.destination_name, coordinates=row.destination_coordinates), created_at=iso(row.created_at))
               for row in rows.filter_by(mode=mode()).order_by(SearchHistory.id.desc()).limit(30)])


@api.route("/saved-routes", methods=["GET", "POST"])
def saved():
    if request.method == "GET":
        return ok([dict(id=row.id, name=row.route_name, distance_m=row.distance, duration_s=row.duration,
                        created_at=iso(row.created_at), **row.analysis_snapshot)
                   for row in mine(SavedRoutes).order_by(SavedRoutes.id.desc()).limit(100)])
    value = body()
    route_id = label(value.get("route_id"), "route ID", 24)
    if len(route_id) != 24 or any(c not in "0123456789abcdef" for c in route_id):
        raise ApiError("INVALID_ROUTE", "Select a route from the current analysis.")
    snapshots, lock = current_app.extensions["route_snapshots"]
    with lock:
        entry = snapshots.get((g.data_scope, route_id))
    if not entry or time.monotonic() - entry[0] >= 1200:
        raise ApiError("STALE_ANALYSIS", "Run a new analysis before saving this route.", 404)
    _, origin, destination, route = entry
    if mine(SavedRoutes).count() >= 100:
        raise ApiError("SAVED_ROUTE_LIMIT", "Delete a saved route before adding another.", 422)
    name = label(value.get("name", f'{origin["name"][:50]} to {destination["name"][:50]}'), "route name", 120)
    item = SavedRoutes(session_id=g.data_scope, route_name=name, route_geometry=route["geometry"],
                       distance=route["distance_m"], duration=route["duration_s"],
                       analysis_snapshot=dict(origin=origin, destination=destination, mode=mode(), travel_mode=route.get("travel_mode", "walk"),
                                              analysed_at=route["analysis_timestamp"], observed_score=route["observed_score"],
                                              confidence=route["confidence"]))
    db.session.add(item)
    db.session.commit()
    return ok(dict(id=item.id, name=item.route_name), 201)


@api.delete("/saved-routes/<int:item_id>")
def delete_saved(item_id):
    if not mine(SavedRoutes).filter_by(id=item_id).delete():
        raise ApiError("NOT_FOUND", "The saved route was not found.", 404)
    db.session.commit()
    return ok(dict(deleted=True))


def report_data(row, own=False):
    result = dict(id=row.id, coordinates=[row.longitude, row.latitude], category=row.category,
                  status="expired" if row.expires_at <= utc() else row.verification_status,
                  created_at=iso(row.created_at), own=own)
    if own:
        result["description"] = row.description
    return result


@api.route("/reports", methods=["GET", "POST"])
def reports():
    rows = mine(CommunityReports).filter_by(mode=mode())
    if request.method == "GET":
        own = rows.order_by(CommunityReports.id.desc()).limit(100).all()
        public = CommunityReports.query.filter(CommunityReports.mode == mode(), CommunityReports.session_id != g.data_scope,
                    CommunityReports.expires_at > utc(), CommunityReports.verification_status == "verified").limit(100)
        return ok([report_data(item, True) for item in own] + [report_data(item) for item in public])
    value = body()
    point = coordinates(value.get("coordinates"))
    category = value.get("category")
    if category not in REPORT_CATEGORIES:
        raise ApiError("INVALID_CATEGORY", "Choose a supported report category.")
    description = label(value.get("description", ""), "description", 400, required=False)
    if rows.filter(CommunityReports.created_at > utc() - timedelta(minutes=10)).count() >= 4:
        raise ApiError("RATE_LIMIT", "Wait before submitting another report.", 429)
    report = CommunityReports(session_id=g.data_scope, mode=mode(), latitude=point[1], longitude=point[0],
                              category=category, description=description, expires_at=utc() + timedelta(days=30))
    db.session.add(report)
    db.session.commit()
    return ok(report_data(report, True), 201)


@api.get("/data-sources")
def sources():
    return ok(dict(mode=mode(), sources=[
        dict(name="OpenStreetMap", purpose="Map, geocoding and mapped indicators", url="https://www.openstreetmap.org/copyright"),
        dict(name="OpenRouteService", purpose="Live walking geometry", url="https://playground.heigit.org/"),
        dict(name="Valhalla", purpose="OpenStreetMap routing for walking, cycling, motorbikes and cars", url="https://valhalla.github.io/valhalla/api/route/api-reference/"),
        dict(name="City of Melbourne", purpose="Published hourly footfall at participating sensors", url="https://data.melbourne.vic.gov.au/explore/dataset/pedestrian-counting-system-monthly-counts-per-hour/"),
        dict(name="Police UK", purpose="Monthly anonymised incident counts in supported areas", url="https://data.police.uk/about/"),
        dict(name="Open-Meteo", purpose="Live modelled weather", url="https://open-meteo.com/en/docs"),
    ] if mode() == "real" else [dict(name="SafeStride synthetic fixture", purpose="Illustrative walking graph and evidence")]))

