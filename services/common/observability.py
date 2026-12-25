"""Health endpoint and Prometheus metrics shared by the three services."""
import os
import time

from flask import Response, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest

VERSION = os.getenv("APP_VERSION", "dev")

REQUESTS = Counter("http_requests_total", "HTTP requests handled",
                   ["method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "HTTP request duration", ["endpoint"],
                    buckets=(.005, .01, .025, .05, .1, .25, .5, 1, 2.5, 5, 10))
UNMEASURED = {"/metrics", "/health", "/ready"}


def install(app, service, ready=lambda: None):
    """Add /health, /ready and /metrics. `ready` raises when the service cannot work."""

    @app.before_request
    def start_timer():
        g.started = time.perf_counter()

    @app.after_request
    def record(response):
        # The route pattern, not the raw path, keeps the number of series small.
        endpoint = request.url_rule.rule if request.url_rule else "unmatched"
        if endpoint not in UNMEASURED:
            REQUESTS.labels(request.method, endpoint, response.status_code).inc()
            LATENCY.labels(endpoint).observe(time.perf_counter() - g.started)
        return response

    @app.get("/health")
    def health():
        return jsonify(status="ok", service=service, version=VERSION)

    @app.get("/ready")
    def readiness():
        try:
            ready()
        except Exception as error:
            app.logger.warning("not ready: %s", error)
            return jsonify(status="unavailable", service=service), 503
        return jsonify(status="ready", service=service)

    @app.get("/metrics")
    def metrics():
        return Response(generate_latest(), content_type=CONTENT_TYPE_LATEST)
