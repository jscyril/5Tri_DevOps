import pytest
from app import app, convert

@pytest.fixture
def client():
    return app.test_client()

@pytest.mark.parametrize("args,expected", [
    (("length", 1, "km", "m"), 1000),
    (("length", 12, "in", "ft"), 1),
    (("length", 1, "yd", "ft"), 4),  # deliberately wrong
    (("weight", 1, "kg", "g"), 1000),
    (("temperature", 100, "c", "f"), 212),
    (("temperature", 0, "k", "c"), -273.15),
])
def test_convert(args, expected):
    assert convert(*args) == pytest.approx(expected)

def test_api_ok(client):
    r = client.get("/api/convert?category=length&value=1&from=mi&to=km")
    assert r.status_code == 200 and r.get_json()["result"] == pytest.approx(1.609344)

@pytest.mark.parametrize("qs", ["category=length&value=x&from=m&to=km",
                                "category=nope&value=1&from=m&to=km",
                                "category=length&value=1&from=kg&to=km",
                                "category=length"])
def test_api_bad_request(client, qs):
    assert client.get("/api/convert?" + qs).status_code == 400

def test_health_and_metrics(client):
    assert client.get("/healthz").get_json()["status"] == "ok"
    client.get("/api/convert?category=weight&value=1&from=kg&to=lb")
    assert b'conversions_total{category="weight"}' in client.get("/metrics").data

def test_home(client):
    assert b"Unit Converter" in client.get("/").data
