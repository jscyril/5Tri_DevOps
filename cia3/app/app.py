import os
import socket
from flask import Flask, jsonify

app = Flask(__name__)


@app.route("/")
def home():
    color = os.getenv("APP_COLOR", "gray")
    return f"""<html><body style="background:{color};color:white;font-family:sans-serif;padding:40px">
<h1>{os.getenv("APP_MESSAGE", "Hello from Kubernetes!")}</h1>
<p>Environment: <b>{os.getenv("APP_ENV", "not set")}</b></p>
<p>Served by pod: <b>{socket.gethostname()}</b></p>
<p>DB user: <b>{os.getenv("DB_USER", "not set")}</b> | DB password loaded: <b>{"yes" if os.getenv("DB_PASSWORD") else "no"}</b></p>
</body></html>"""


@app.route("/health")
def health():
    return jsonify(status="ok")


@app.route("/config")
def config():
    # never return the secret itself, only whether it arrived
    return jsonify(
        APP_ENV=os.getenv("APP_ENV"),
        APP_COLOR=os.getenv("APP_COLOR"),
        APP_MESSAGE=os.getenv("APP_MESSAGE"),
        DB_USER=os.getenv("DB_USER"),
        DB_PASSWORD_SET=bool(os.getenv("DB_PASSWORD")),
        pod=socket.gethostname(),
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
