from app.models import Account
from app.services.demo import PLACES


def test_account_data_and_logout(app, client, mutation):
    credentials = {"email": " Rider@Example.test ", "password": "example-passphrase"}
    client.put("/api/preferences", json={"max_detour": 51}, headers=mutation)
    assert client.get("/api/account").json["data"] is None
    response = client.post("/api/account/register", json=credentials, headers=mutation)
    assert response.status_code == 201
    assert response.json["data"] == {"email": "rider@example.test"}
    assert client.get("/api/preferences").json["data"]["max_detour"] == 30
    client.put("/api/preferences", json={"max_detour": 64}, headers=mutation)
    trip = {"origin": PLACES[0], "destination": PLACES[1]}
    route = client.post("/api/routes", json=trip, headers=mutation).json["data"]["routes"][0]
    assert client.post("/api/saved-routes", json={"route_id": route["id"]}, headers=mutation).status_code == 201

    other = app.test_client()
    assert other.get("/api/saved-routes").json["data"] == []
    assert other.post("/api/account/login", json=credentials, headers=mutation).status_code == 200
    assert other.get("/api/preferences").json["data"]["max_detour"] == 64
    assert len(other.get("/api/saved-routes").json["data"]) == 1

    previous_cookie = client.get_cookie(app.config["SESSION_COOKIE_NAME"])
    assert client.post("/api/account/logout", headers=mutation).status_code == 200
    assert client.get("/api/account").json["data"] is None
    assert client.get("/api/preferences").json["data"]["max_detour"] == 51
    replay = app.test_client()
    replay.set_cookie(previous_cookie.key, previous_cookie.value)
    assert replay.get("/api/account").json["data"] is None
    assert replay.get("/api/saved-routes").json["data"] == []


def test_account_validation_and_password_storage(app, client, mutation):
    credentials = {"email": "rider@example.test", "password": "example-passphrase"}
    assert client.post("/api/account/register", json=credentials).status_code == 403
    assert client.post("/api/account/register", json={**credentials, "password": "short"}, headers=mutation).status_code == 400
    assert client.post("/api/account/register", json=credentials, headers=mutation).status_code == 201
    assert client.post("/api/account/register", json=credentials, headers=mutation).status_code == 409
    assert client.post("/api/account/login", json={**credentials, "password": "wrong"}, headers=mutation).status_code == 401
    with app.app_context():
        stored = Account.query.filter_by(email=credentials["email"]).one()
        assert stored.password_hash != credentials["password"]
