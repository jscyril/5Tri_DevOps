# Minimal Alertmanager webhook receiver: prints each notification it gets.
import json
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        for a in body["alerts"]:
            print(f"{datetime.now():%H:%M:%S} [{a['status'].upper()}] {a['labels']['alertname']} "
                  f"(severity={a['labels'].get('severity')}) - {a['annotations'].get('summary')}", flush=True)
        self.send_response(200)
        self.end_headers()

    def log_message(self, *args):
        pass

print("webhook receiver listening on :5001", flush=True)
HTTPServer(("", 5001), Handler).serve_forever()
