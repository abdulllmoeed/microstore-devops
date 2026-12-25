"""One worker per pod: Prometheus counters stay correct and the HPA adds capacity as pods."""
import os
import time

bind = f"0.0.0.0:{os.environ['PORT']}"
workers = 1
threads = 8
worker_class = "gthread"
worker_tmp_dir = "/dev/shm"
timeout = 120
# Closing each connection lets new replicas receive traffic straight away.
keepalive = 0
graceful_timeout = 20


def post_worker_init(worker):
    """Create the tables, waiting for the database when it starts after the service."""
    import app
    if not hasattr(app, "init_db"):
        return
    for attempt in range(1, 13):
        try:
            return app.init_db()
        except Exception as error:
            worker.log.warning("database not ready (attempt %d): %s", attempt, error)
            time.sleep(3)
    raise RuntimeError("database did not become ready")
