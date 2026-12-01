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
        assert len(inspect(db.engine).get_table_names()) == 7
    for endpoint in ("/api/routes", "/api/routes/analyze", "/api/routes/compare", "/api/routes/optimize"):
        response = client.post(endpoint, json=trip(), headers=mutation)
        assert response.status_code == 200
        result = response.json["data"]
        assert result["strategy"] == "graph_weighted"
        assert len(result["routes"]) == 3
        assert all(route["geometry"]["type"] == "LineString" and route["analysis_timestamp"] for route in result["routes"])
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


def test_community_reporting_and_demo_isolation(app, client, mutation):
    assert client.post("/api/reports",json={"category":"bogus","coordinates":[0,0]},headers=mutation).status_code == 400
    item = client.post("/api/reports",json={"category":"Broken streetlight","coordinates":[77.59,12.97]},headers=mutation)
    assert item.status_code == 201 and item.json["data"]["status"] == "pending"
    assert app.test_client().get("/api/reports").json["data"] == []
    result = app.test_cli_runner().invoke(args=["moderate-report",str(item.json["data"]["id"]),"verified"])
    assert result.exit_code == 0
    assert len(app.test_client().get("/api/reports").json["data"]) == 1
    app.config["DEMO_MODE"] = False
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
    app.config.update(DEMO_MODE=False, LOCAL_NETWORK_GEOJSON=str(file))
    def offline(*args, **kwargs):
        raise ApiError("PROVIDER_UNAVAILABLE", "Provider unavailable", 503)
    monkeypatch.setattr(providers, "overpass", offline)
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
    assert output == [dict(geometry=feature["geometry"],distance_m=1450,duration_s=1100)]
    assert all(call[1].endswith("/v2/directions/foot-walking/geojson") and call[2]["private"] for call in calls)
    assert calls[0][2]["json"]["preference"] == "shortest"
    assert calls[1][2]["json"]["alternative_routes"]["target_count"] == 3


def test_overpass_batches_corridor_and_returns_facility_centres(app, monkeypatch):
    items = [dict(type="way", id=1, tags=dict(amenity="hospital"), center=dict(lat=12.97,lon=77.59))]
    def fetch(provider, url, **kwargs):
        query = kwargs["data"]["data"]
        assert provider == "Overpass"
        assert ');out geom;(nwr["amenity"' in query
        assert query.endswith(");out center;")
        assert query.count("12.9773,77.5918,12.9785,77.6042") == 5
        return {"elements":items}, "2026-01-01T00:00:00Z", False
    monkeypatch.setattr(providers,"fetch",fetch)
    with app.app_context():
        assert providers.overpass([p["coordinates"] for p in PLACES[:2]])[0] == items

