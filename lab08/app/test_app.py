from app import app

def test_endpoints_and_metrics():
    c = app.test_client()
    assert c.get("/").status_code == 200
    assert c.get("/error").status_code == 500
    m = c.get("/metrics").data.decode()
    assert 'http_requests_total{endpoint="/error",method="GET",status="500"} 1.0' in m
    assert "http_request_duration_seconds_bucket" in m
