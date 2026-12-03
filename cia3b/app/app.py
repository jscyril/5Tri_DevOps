"""Unit Converter: a small stateless web app + JSON API, instrumented for Prometheus."""
import os, time
from flask import Flask, request, jsonify, g, render_template_string
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST

app = Flask(__name__)
VERSION = os.getenv("APP_VERSION", "dev")

REQUESTS = Counter("http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request latency", ["endpoint"])
CONVERSIONS = Counter("conversions_total", "Successful conversions", ["category"])

# factors to a base unit per category (metre, kilogram, litre)
UNITS = {
    "length": {"mm": 0.001, "cm": 0.01, "m": 1, "km": 1000, "in": 0.0254, "ft": 0.3048, "yd": 0.9144, "mi": 1609.344},
    "weight": {"g": 0.001, "kg": 1, "lb": 0.45359237, "oz": 0.028349523125},
    "volume": {"ml": 0.001, "l": 1, "gal": 3.785411784, "cup": 0.2365882365},
    "temperature": {"c": None, "f": None, "k": None},
}

def convert(category, value, frm, to):
    units = UNITS[category]  # KeyError -> unknown category
    if frm not in units or to not in units:
        raise KeyError(f"unknown unit for {category}")
    if category == "temperature":
        c = {"c": value, "f": (value - 32) * 5 / 9, "k": value - 273.15}[frm]
        return {"c": c, "f": c * 9 / 5 + 32, "k": c + 273.15}[to]
    return value * units[frm] / units[to]

@app.before_request
def start_timer():
    g.start = time.time()

@app.after_request
def record_metrics(resp):
    if request.path != "/metrics":
        LATENCY.labels(request.path).observe(time.time() - g.start)
        REQUESTS.labels(request.method, request.path, resp.status_code).inc()
    return resp

@app.get("/api/units")
def units():
    return jsonify({k: list(v) for k, v in UNITS.items()})

@app.get("/api/convert")
def api_convert():
    q = request.args
    try:
        result = convert(q["category"], float(q["value"]), q["from"], q["to"])
    except (KeyError, ValueError) as e:
        return jsonify(error=f"bad request: {e}"), 400
    CONVERSIONS.labels(q["category"]).inc()
    return jsonify(category=q["category"], value=float(q["value"]), **{"from": q["from"], "to": q["to"]},
                   result=round(result, 6))

@app.get("/healthz")
def healthz():
    return jsonify(status="ok", version=VERSION)

@app.get("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Unit Converter</title>
<style>body{font-family:system-ui;max-width:28rem;margin:3rem auto;padding:0 1rem}
input,select,button{font-size:1rem;padding:.4rem;margin:.2rem 0;width:100%}</style></head><body>
<h1>Unit Converter</h1><p>version {{v}}</p>
<label>Category <select id="cat"></select></label>
<label>Value <input id="val" type="number" value="1" step="any"></label>
<label>From <select id="from"></select></label>
<label>To <select id="to"></select></label>
<button id="go">Convert</button><p id="out" aria-live="polite"></p>
<script>
const $=id=>document.getElementById(id);let U={};
const fill=()=>{for(const s of ["from","to"])$(s).innerHTML=U[$("cat").value].map(u=>`<option>${u}</option>`).join("");$("to").selectedIndex=1};
fetch("/api/units").then(r=>r.json()).then(d=>{U=d;$("cat").innerHTML=Object.keys(d).map(c=>`<option>${c}</option>`).join("");fill()});
$("cat").onchange=fill;
$("go").onclick=async()=>{const p=new URLSearchParams({category:$("cat").value,value:$("val").value,from:$("from").value,to:$("to").value});
const d=await (await fetch("/api/convert?"+p)).json();$("out").textContent=d.error||`${d.value} ${d.from} = ${d.result} ${d.to}`};
</script></body></html>"""

@app.get("/")
def home():
    return render_template_string(PAGE, v=VERSION)

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
