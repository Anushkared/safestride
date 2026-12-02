import json

import pytest
import requests
from sqlalchemy import inspect

from app.models import RouteAnalysis, db
from app.services import providers
from app.services.demo import PLACES
from app.validation import ApiError


def trip():
    return dict(origin=PLACES[0], destination=PLACES[1])


def test_database_and_all_route_endpoints(app, client, mutation):
    assert client.get("/api/health").json["data"]["mode"] == "demo"
    with app.app_context():
        assert len(inspect(db.engine).get_table_names()) == 9
    for endpoint in ("/api/routes", "/api/routes/analyze", "/api/routes/compare", "/api/routes/optimize"):
        response = client.post(endpoint, json=trip(), headers=mutation)
        assert response.status_code == 200
        result = response.json["data"]
        assert result["strategy"] == "graph_weighted"
        assert len(result["routes"]) == 3
        assert all(route["geometry"]["type"] == "LineString" and route["analysis_timestamp"] for route in result["routes"])
        for route in result["routes"]:
            context = route["route_context"]
            sample = context["demonstration"]
            assert len(route["lamps"]) == 5 and sample["source"] == "SafeStride synthetic fixture"
            assert sample["crowd"]["minutes"] == 15 and sample["crowd"]["pedestrians"] > 0
            assert sample["incidents"] and all(item["id"].startswith("demo-") for item in sample["incidents"])
            assert context["footfall"] is None and context["incident_reports"] is None
    with app.app_context():
        assert db.session.query(RouteAnalysis).count() == 3


def test_search_opt_in_and_deletion(app, client, mutation):
    places = client.get("/api/locations/search?q=Aster").json["data"]
    assert places[0]["name"] == "Aster Commons"
    client.post("/api/routes", json=trip(), headers=mutation)
    assert client.get("/api/history").json["data"] == []
    client.put("/api/preferences", json={"history_enabled":True}, headers=mutation)
    client.post("/api/routes", json=trip(), headers=mutation)
    assert len(client.get("/api/history").json["data"]) == 1
    assert app.test_client().get("/api/history").json["data"] == []
    client.delete("/api/history", headers=mutation)
    assert client.get("/api/history").json["data"] == []


def test_saved_route_isolation(app, client, mutation):
    routes = client.post("/api/routes", json=trip(), headers=mutation).json["data"]["routes"]
    item = client.post("/api/saved-routes",json={"route_id":routes[0]["id"],"observed_score":999},headers=mutation)
    assert item.status_code == 201
    second = app.test_client()
    assert second.get("/api/saved-routes").json["data"] == []
    assert second.post("/api/saved-routes",json={"route_id":routes[0]["id"]},headers=mutation).status_code == 404
    saved = client.get("/api/saved-routes").json["data"][0]
    assert saved["observed_score"] == routes[0]["observed_score"]
    assert second.delete(f'/api/saved-routes/{saved["id"]}',headers=mutation).status_code == 404
    assert client.delete(f'/api/saved-routes/{saved["id"]}',headers=mutation).status_code == 200


def test_validation_and_csrf(client, mutation):
    assert client.post("/api/routes",json=trip()).status_code == 403
    assert client.post("/api/routes",json=trip(),headers={**mutation,"Origin":"https://untrusted.example"}).status_code == 403
    assert client.get("/api/locations/reverse?lat=91&lon=0").status_code == 400
    assert client.post("/api/routes", json={"origin": PLACES[0], "destination": PLACES[0]}, headers=mutation).json["error"]["code"] == "IDENTICAL_LOCATIONS"
    assert client.post("/api/routes", json={**trip(), "departure":"2026-12-01T12:00"}, headers=mutation).status_code == 400
    assert client.put("/api/preferences",json={"safety_preference":5},headers=mutation).status_code == 400


def test_address_catalog_uses_only_named_public_places(app, tmp_path, monkeypatch):
    from datetime import datetime

    app.instance_path = str(tmp_path)
    directory = tmp_path / "public-data"
    directory.mkdir()
    (directory / "davanagere-osm.json").write_text(json.dumps({
        "data_timestamp": "2026-12-01T01:00:00Z",
        "elements": [
            {"lon":75.92, "lat":14.46, "tags":{"name":"Central Books", "shop":"books"}},
            {"lon":75.92, "lat":14.47, "tags":{"name":"Private house", "building":"house"}},
            {"lon":75.93, "lat":14.46, "tags":{"name":"Former Market", "shop":"closed"}},
        ],
    }))
    monkeypatch.setattr(providers, "utc", lambda: datetime(2026, 12, 2))
    client = app.test_client()
    assert client.get("/api/locations/catalog").json["data"] == PLACES
    app.config["DEMO_MODE"] = False
    assert client.get("/api/locations/catalog").json["data"] == [
        {"name":"Central Books", "address":"Davanagere", "coordinates":[75.92,14.46], "source":"OpenStreetMap"}
    ]


def test_community_reporting_and_demo_isolation(app, client, mutation):
    assert client.post("/api/reports",json={"category":"bogus","coordinates":[0,0]},headers=mutation).status_code == 400
    item = client.post("/api/reports",json={"category":"Broken streetlight","coordinates":[77.59,12.97]},headers=mutation)
    assert item.status_code == 201 and item.json["data"]["status"] == "pending"
    assert app.test_client().get("/api/reports").json["data"] == []
    result = app.test_cli_runner().invoke(args=["moderate-report",str(item.json["data"]["id"]),"verified"])
    assert result.exit_code == 0
    assert len(app.test_client().get("/api/reports").json["data"]) == 1
    app.config.update(DEMO_MODE=False, VALHALLA_URL="", ORS_API_KEY="")
    assert client.get("/api/reports").json["data"] == []
    assert client.get("/api/health").json["data"]["demo_places"] == []
    assert client.post("/api/routes",json=trip(),headers=mutation).json["error"]["code"] == "ROUTING_SETUP"


def test_timeout_and_candidate_fallback(app, client, mutation, monkeypatch):
    def timeout(*args,**kwargs):
        raise requests.Timeout()
    monkeypatch.setattr(providers.requests,"request",timeout)
    app.config["GEOCODING_USER_AGENT"] = "SafeStrideTest/1.0 (test@example.invalid)"
    app.config["DEMO_MODE"] = False
    response = client.get("/api/locations/search?q=Bengaluru")
    assert response.status_code == 503
    assert response.json["error"]["code"] == "PROVIDER_UNAVAILABLE"

    candidate = dict(geometry=dict(type="LineString",coordinates=[PLACES[0]["coordinates"],PLACES[1]["coordinates"]]),
                     distance_m=1450,duration_s=1200)
    monkeypatch.setattr(providers,"directions",lambda *_: [candidate,candidate])
    response = client.post("/api/routes",json=trip(),headers=mutation)
    result = response.json["data"]
    assert result["strategy"] == "provider_candidate_ranking"
    assert len(result["routes"]) == 1
    assert result["routes"][0]["classification"] == "Insufficient data"
    assert all(f["score"] is None for f in result["routes"][0]["indicators"])


def test_historical_import(app, tmp_path):
    file = tmp_path / "incidents.csv"
    file.write_text("latitude,longitude,category,incident_timestamp,source,verification_status\n12.9,77.6,Example,2025-01-01T00:00:00Z,Test,verified\n")
    runner = app.test_cli_runner()
    assert runner.invoke(args=["import-incidents",str(file)]).exit_code == 0
    assert runner.invoke(args=["import-incidents",str(file)]).exit_code == 0
    from app.models import HistoricalIncidents
    with app.app_context():
        assert db.session.query(HistoricalIncidents).count() == 1


def test_configured_pedestrian_network_uses_tags_and_access(app, client, mutation, tmp_path, monkeypatch):
    start, end = PLACES[0]["coordinates"], [77.595, 12.9773]
    midpoint = [77.5933, 12.9773]
    file = tmp_path / "network.geojson"
    def segment(points, tags):
        return dict(type="Feature", properties=tags, geometry=dict(type="LineString", coordinates=points))
    file.write_text(json.dumps(dict(type="FeatureCollection", features=[
        segment([start,midpoint], {"highway":"footway","lit":"yes","oneway:foot":"yes"}),
        segment([midpoint,end], {"highway":"steps","lit":"no"}),
        segment([start,end], {"highway":"footway","access":"private"}),
    ])))
    app.config.update(DEMO_MODE=False, LOCAL_NETWORK_GEOJSON=str(file), VALHALLA_URL="", ORS_API_KEY="")
    def offline(*args, **kwargs):
        raise ApiError("PROVIDER_UNAVAILABLE", "Provider unavailable", 503)
    monkeypatch.setattr(providers, "overpass_corridor", offline)
    monkeypatch.setattr(providers, "weather", offline)
    payload = dict(origin=PLACES[0], destination=dict(name="End", coordinates=end))
    data = client.post("/api/routes", json=payload, headers=mutation).json["data"]
    assert data["strategy"] == "graph_weighted"
    assert data["routes"][0]["geometry"]["coordinates"] == [start,midpoint,end]
    lighting = data["routes"][0]["indicators"][0]
    assert lighting["source"] == "Local pedestrian network"
    assert lighting["lit_m"] > 0 and lighting["unlit_m"] > 0
    reverse = client.post("/api/routes", json=dict(origin=payload["destination"], destination=payload["origin"]), headers=mutation)
    assert reverse.json["error"]["code"] == "ROUTING_SETUP"


def test_ors_adapter_uses_foot_walking_and_keeps_returned_geometry(app, monkeypatch):
    calls = []
    feature = dict(geometry=dict(type="LineString", coordinates=[PLACES[0]["coordinates"],PLACES[1]["coordinates"]]),
                   properties=dict(summary=dict(distance=1450,duration=1100)))
    def fetch(provider, url, **kwargs):
        calls.append((provider,url,kwargs))
        return dict(features=[feature] if len(calls) == 1 else []), "2026-01-01T00:00:00Z", False
    app.config["ORS_API_KEY"] = "test-key"
    monkeypatch.setattr(providers,"fetch",fetch)
    with app.app_context():
        output = providers.directions(PLACES[0]["coordinates"],PLACES[1]["coordinates"])
    assert output == [dict(geometry=feature["geometry"],distance_m=1450,duration_s=1100,routing_source="OpenRouteService")]
    assert all(call[1].endswith("/v2/directions/foot-walking/geojson") and call[2]["private"] for call in calls)
    assert calls[0][2]["json"]["preference"] == "shortest"
    assert calls[1][2]["json"]["alternative_routes"]["target_count"] == 3


def test_overpass_batches_corridor_and_returns_facility_centres(app, monkeypatch):
    items = [dict(type="way", id=1, tags=dict(amenity="hospital"), center=dict(lat=12.97,lon=77.59))]
    def fetch(provider, url, **kwargs):
        query = kwargs["params"]["data"]
        assert provider == "Overpass"
        assert ');out geom;(nwr["amenity"' in query
        assert query.endswith(");out center;")
        assert query.count("12.9773,77.5918,12.9785,77.6042") == 7
        assert 'nwr["shop"]' in query and 'nwr["building"~' in query
        return {"elements":items, "osm3s":{"timestamp_osm_base":"2026-12-01T06:00:00Z"}}, "2026-12-01T06:15:00Z", False
    monkeypatch.setattr(providers,"fetch",fetch)
    with app.app_context():
        result = providers.overpass_corridor([p["coordinates"] for p in PLACES[:2]])
        assert result[0] == items and result[3] == "2026-12-01T06:00:00Z"


def test_live_valhalla_and_osm_context_does_not_add_scoring_weight(app, client, mutation, monkeypatch):
    points = [p["coordinates"] for p in PLACES[:2]]
    app.config.update(DEMO_MODE=False, ORS_API_KEY="")
    geometry = {"type":"LineString", "coordinates":points}
    record = dict(type="node", id=2, lon=points[0][0], lat=points[0][1], tags=dict(shop="bakery"))
    def fetch(provider, url, **kwargs):
        if provider == "Valhalla":
            query = json.loads(kwargs["params"]["json"])
            assert query["costing"] == "pedestrian"
            assert query["shape_format"] == "geojson"
            return {"routes":[dict(geometry=geometry,distance=1500,duration=1000)]}, "2026-12-01T06:15:00Z", False
        if provider == "Overpass":
            return {"elements":[record], "osm3s":{"timestamp_osm_base":"2026-12-01T06:00:00Z"}}, "2026-12-01T06:15:00Z", False
        raise ApiError("PROVIDER_UNAVAILABLE","Unavailable",503)
    monkeypatch.setattr(providers,"fetch",fetch)
    response = client.post("/api/routes",json=trip(),headers=mutation)
    route = response.json["data"]["routes"][0]
    assert route["geometry"] == geometry and route["routing_source"] == "Valhalla"
    assert route["route_context"]["osm"]["shops"] == 1
    assert route["route_context"]["footfall"] is None
    assert "Shortest of returned routes" in route["labels"]
    assert route["observed_score"] is None and route["confidence"] == 0


def test_covered_alternative_keeps_local_evidence_when_shared_map_lookup_fails(app, client, mutation, monkeypatch):
    app.config["DEMO_MODE"] = False
    start, end = [place["coordinates"] for place in PLACES[:2]]
    covered = [start, end]
    outside = [start, [77.6, 13.02], end]
    record = dict(type="node", id=1, lon=start[0], lat=start[1], tags=dict(shop="books"))
    snapshot = ([record], "2026-12-01T10:00:00Z", True, "2026-12-01T09:00:00Z")
    monkeypatch.setattr(providers, "directions", lambda *_: [
        dict(geometry={"type":"LineString", "coordinates":points}, distance_m=metres, duration_s=metres)
        for points, metres in ((covered, 1400), (outside, 10000))
    ])
    monkeypatch.setattr(providers, "local_osm_snapshot", lambda points: snapshot if points == covered else None)

    def offline(*args, **kwargs):
        raise ApiError("PROVIDER_UNAVAILABLE", "Unavailable", 503)

    monkeypatch.setattr(providers, "osm_snapshot", offline)
    monkeypatch.setattr(providers, "weather", offline)
    response = client.post("/api/routes", json=trip(), headers=mutation)
    assert response.status_code == 200
    routes = sorted(response.json["data"]["routes"], key=lambda route: route["distance_m"])
    assert routes[0]["route_context"]["osm"]["shops"] == 1
    assert routes[0]["route_context"]["osm"]["stale"] is True
    assert routes[1]["route_context"]["osm"] is None


def test_footfall_rejects_old_and_deduplicates_minute_readings(app, monkeypatch):
    from datetime import datetime
    from app.services import route_context
    app.config["MELBOURNE_FOOTFALL"] = True
    monkeypatch.setattr(route_context, "utc", lambda: datetime(2026, 12, 1, 11))
    position = {"lon":144.96,"lat":-37.81}
    def fetch(provider, url, **kwargs):
        if url == route_context.MELBOURNE_SENSORS:
            return {"results":[{"location_id":8,"location":position}]}, "2026-12-01T11:00:00Z", False
        def reading(stamp, count):
            return dict(location_id=8,sensing_datetime=stamp,total_of_directions=count)
        return {"results":[reading("2026-12-01T10:50:00Z",21), reading("2026-12-01T10:50:00Z",21),
                           reading("2026-12-01T08:00:00Z",99)]}, "2026-12-01T11:00:00Z", False
    monkeypatch.setattr(route_context,"fetch",fetch)
    with app.app_context():
        result = route_context.melbourne_minutes([144.96,-37.81])
    assert len(result[0]["results"]) == 2
    summary = route_context.melbourne_context([[144.96,-37.81],[144.961,-37.81]], result)
    assert summary["interval"] == "minute"
    assert [item["count"] for item in summary["sensors"]] == [21]


@pytest.mark.parametrize(("travel_mode", "costing"), [
    ("bicycle", "bicycle"), ("motorbike", "motorcycle"), ("cab", "auto"),
])
def test_road_modes_use_provider_profiles_and_show_shops(app, client, mutation, monkeypatch, travel_mode, costing):
    origin = dict(name="Bengaluru", coordinates=[77.6,12.97])
    destination = dict(name="Mysuru", coordinates=[76.65,12.31])
    geometry = dict(type="LineString", coordinates=[origin["coordinates"], destination["coordinates"]])
    app.config.update(DEMO_MODE=False)
    def fetch(provider, url, **kwargs):
        assert provider == "Valhalla"
        assert json.loads(kwargs["params"]["json"])["costing"] == costing
        return {"routes":[dict(geometry=geometry,distance=142000,duration=8900)]}, None, False
    def shops(paths):
        assert paths == [geometry["coordinates"]]
        record = dict(type="node",id=13,lon=77.6,lat=12.97,tags=dict(shop="bakery",name="Baker",opening_hours="24/7"))
        return [record], "2026-12-01T06:15:00Z", False, "2026-12-01T06:00:00Z", [True]
    monkeypatch.setattr(providers,"fetch",fetch)
    monkeypatch.setattr(providers,"overpass_route_shops",shops)
    data = client.post("/api/routes",json=dict(origin=origin,destination=destination,travel_mode=travel_mode),headers=mutation).json["data"]
    assert data["travel_mode"] == travel_mode and data["strategy"] == "road_routing"
    route = data["routes"][0]
    assert route["distance_m"] == 142000 and route["observed_score"] is None and route["indicators"] == []
    osm = route["route_context"]["osm"]
    assert osm["sampled"] and osm["residential_buildings"] is None
    assert osm["shop_markers"][0]["hours"] == "24/7"
    saved = client.post("/api/saved-routes",json={"route_id":route["id"]},headers=mutation)
    assert saved.status_code == 201
    assert client.get("/api/saved-routes").json["data"][0]["travel_mode"] == travel_mode


def test_travel_mode_validation_and_offline_scope(client, mutation):
    assert client.post("/api/routes",json={**trip(),"travel_mode":"airplane"},headers=mutation).json["error"]["code"] == "INVALID_TRAVEL_MODE"
    assert client.post("/api/routes",json={**trip(),"travel_mode":"cab"},headers=mutation).json["error"]["code"] == "LIVE_MODE_REQUIRED"


def test_route_uses_downloaded_csv_when_overpass_is_unavailable(app, client, mutation, monkeypatch, tmp_path):
    import csv

    from app.models import iso, utc
    from app.services.place_csv import FIELDS, LICENCE, SOURCE

    app.config.update(DEMO_MODE=False)
    app.instance_path = str(tmp_path)
    directory = tmp_path / "public-data"
    directory.mkdir()
    stamp = iso(utc())
    with (directory / "davanagere-places.csv").open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        common = dict(osm_type="node", latitude=14.47, observed_at=stamp, retrieved_at=stamp, source=SOURCE, licence=LICENCE)
        writer.writerow(dict(common, osm_id=1, longitude=75.92, kind="shop", name="Test bakery", category="bakery"))
        writer.writerow(dict(common, osm_id=2, longitude=75.92, kind="street_lamp"))
        writer.writerow(dict(common, osm_id=3, longitude=75.93, kind="shop", name="Outside corridor", category="bakery"))

    def unavailable(*args):
        raise ApiError("PROVIDER_UNAVAILABLE", "Unavailable", 503)

    def directions(start, end, mode):
        return [dict(geometry=dict(type="LineString", coordinates=[start, end]), distance_m=300, duration_s=60)]

    monkeypatch.setattr(providers, "overpass_route_shops", unavailable)
    monkeypatch.setattr(providers, "valhalla_directions", directions)
    payload = dict(origin=dict(name="A", coordinates=[75.919,14.47]),
                   destination=dict(name="B", coordinates=[75.921,14.47]), travel_mode="cab")
    route = client.post("/api/routes", json=payload, headers=mutation).json["data"]["routes"][0]
    context = route["route_context"]
    assert context["osm"]["downloaded"] and context["osm"]["shops"] == 1
    assert "demonstration" not in context
    assert context["osm"]["shop_markers"][0]["name"] == "Test bakery"
    assert context["osm"]["shop_markers"][0]["hours"] == ""
    assert context["lamp_inventory"]["count"] == 1
    assert context["lamp_inventory"]["markers"] == [[75.92, 14.47]]
    assert route["indicators"] == [] and context["incident_reports"] is None
    for key in ("origin", "destination"):
        payload[key]["coordinates"][1] = 14.48
    context = client.post("/api/routes", json=payload, headers=mutation).json["data"]["routes"][0]["route_context"]
    assert context["osm"] is None and context["lamp_inventory"] is None


def test_shop_sampling_stays_bounded_on_long_routes(app, monkeypatch):
    def snapshot(query, **kwargs):
        assert query.count("around:150") == 8
        assert len(query) < 2400
        return {"elements":[]}, None, False
    monkeypatch.setattr(providers,"osm_snapshot",snapshot)
    with app.app_context():
        assert providers.overpass_route_shops([[[77.6,12.97],[76.65,12.31]]])[-1] == [True]


def test_davanagere_directory_matches_verified_addresses_without_scoring(app, client, mutation, monkeypatch, tmp_path):
    import csv
    from io import StringIO
    from zipfile import ZipFile

    from app.services import davanagere

    root = tmp_path / "public-data"
    root.mkdir()
    name, address = next(iter(davanagere.STORE_LOCATIONS))
    with ZipFile(root / davanagere.ARCHIVE, "w") as bundle:
        for table, columns in davanagere.TABLES.items():
            out = StringIO()
            writer = csv.DictWriter(out, fieldnames=(*columns, *davanagere.PROVENANCE))
            writer.writeheader()
            if table == "Shops":
                writer.writerow(dict(name=name, address_or_area=address, opening_hours="Directory hours", source="Provided listing"))
                writer.writerow(dict(name=name, address_or_area="Different address", source="Provided listing"))
            bundle.writestr(table + ".csv", out.getvalue())

    assert client.get("/api/datasets/davanagere").json["data"] is None
    app.config.update(DEMO_MODE=False)
    listing, unmatched = client.get("/api/datasets/davanagere").json["data"]["Shops"]
    assert listing["source"] == "Provided listing" and listing["location_source"] == "Reliance store locator"
    assert "coordinates" not in unmatched and unmatched["opening_hours"] is None
    monkeypatch.setattr(providers, "overpass_route_shops", lambda _: None)
    monkeypatch.setattr(providers, "valhalla_directions", lambda a,b,_: [
        dict(geometry=dict(type="LineString", coordinates=[a,b]), distance_m=300, duration_s=60)])
    lon, lat = listing["coordinates"]
    payload = dict(origin=dict(name="A", coordinates=[lon-.001,lat]),
                   destination=dict(name="B", coordinates=[lon+.001,lat]), travel_mode="cab")
    route = client.post("/api/routes", json=payload, headers=mutation).json["data"]["routes"][0]
    assert route["route_context"]["directory_shops"] == [dict(listing, distance_m=0)]
    assert route["indicators"] == []


def test_shop_provider_failure_uses_compact_area_lookup(app, monkeypatch):
    def snapshot(query, **kwargs):
        if "around:150" in query:
            raise ApiError("PROVIDER_UNAVAILABLE", "Unavailable", 503)
        assert query.count("around:260") == 6
        return {"elements":[]}, None, False
    monkeypatch.setattr(providers,"osm_snapshot",snapshot)
    with app.app_context():
        assert providers.overpass_route_shops([[[77.6,12.97],[77.61,12.98]]])[-1] == [True]


@pytest.mark.parametrize("city,bounds,points", [
    ("davanagere", [14.448,75.902,14.482,75.939], [[75.9195682,14.4679807],[75.9226834,14.4671079]]),
    ("bengaluru", [12.965,77.585,12.988,77.615], [[77.5981,12.9758],[77.602,12.9766]]),
])
def test_city_snapshot_respects_age_and_coverage(app, tmp_path, monkeypatch, city, bounds, points):
    from datetime import datetime
    app.instance_path = str(tmp_path)
    directory = tmp_path / "public-data"
    directory.mkdir()
    path = directory / f"{city}-osm.json"
    elements = [{"type":"node","id":10,"tags":{"shop":"bakery"}}]
    path.write_text(json.dumps({"bounds":bounds, "elements":elements,
                                "data_timestamp":"2026-12-01T01:00:00Z", "retrieved_at":"2026-12-01T10:00:00Z"}))
    def offline(*args, **kwargs):
        raise ApiError("PROVIDER_UNAVAILABLE","Offline",503)
    monkeypatch.setattr(providers,"osm_snapshot",offline)
    with app.app_context():
        monkeypatch.setattr(providers,"utc",lambda: datetime(2026,12,1,23))
        assert providers.overpass_corridor(points)[:3] == (elements,"2026-12-01T10:00:00Z",False)
        monkeypatch.setattr(providers,"utc",lambda: datetime(2026,12,2,11))
        assert providers.overpass_corridor(points)[2] is True
        assert providers.overpass_route_shops([points])[4] == [False]
        assert providers.local_osm_snapshot([*points, [76.5,15]]) is None
        monkeypatch.setattr(providers, "osm_snapshot", lambda *args, **kwargs: (
            {"elements": [], "osm3s": {"timestamp_osm_base": "2026-05-31T22:37:44Z"}},
            "2026-12-02T10:59:00Z", False,
        ))
        assert providers.overpass_corridor(points)[0] == elements
        monkeypatch.setattr(providers, "osm_snapshot", offline)
        monkeypatch.setattr(providers,"utc",lambda: datetime(2027,1,2))
        with pytest.raises(ApiError,match="Offline"):
            providers.overpass_corridor(points)

