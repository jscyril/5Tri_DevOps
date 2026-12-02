import random, time
from flask import Flask, request, g
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)
REQUESTS = Counter("http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request latency in seconds", ["endpoint"])

@app.before_request
def start_timer():
    g.start = time.time()

@app.after_request
def record_metrics(resp):
    if request.path != "/metrics":
        LATENCY.labels(request.path).observe(time.time() - g.start)
        REQUESTS.labels(request.method, request.path, resp.status_code).inc()
    return resp

@app.route("/")
def home():
    return "Hello from Lab 8 - observed by Prometheus & Grafana!"

@app.route("/slow")
def slow():
    time.sleep(random.uniform(0.6, 1.2))
    return "slow response"

@app.route("/error")
def error():
    return "simulated failure", 500

@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, threaded=True)
