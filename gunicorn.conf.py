import os


bind = f"0.0.0.0:{os.environ.get('PORT', '10000')}"
workers = int(os.environ.get("WEB_CONCURRENCY", "2"))
worker_class = "sync"

# Keep deploy shutdowns graceful while preventing a stuck request from
# wedging a worker indefinitely.
timeout = 60
graceful_timeout = 30
keepalive = 5

# Periodically recycle workers to contain slow memory growth. Jitter avoids
# replacing every worker at once.
max_requests = 1000
max_requests_jitter = 100

# Avoid worker heartbeat stalls on disk-backed filesystems.
worker_tmp_dir = "/dev/shm"

accesslog = "-"
errorlog = "-"
capture_output = True

# Keep the current Render service/start command. The console shares its infrastructure.
def when_ready(server):
    from itaudit.console_runtime import start
    start(server)

def on_exit(server):
    from itaudit.console_runtime import stop
    stop(server)


def post_worker_init(worker):
    from core.enrollment_notifications import start_worker
    worker.enrollment_delivery = start_worker()
    from community.operations import start_worker as start_invites
    worker.community_delivery = start_invites()


def worker_exit(server, worker):
    if hasattr(worker, 'community_delivery'):
        end, task = worker.community_delivery
        end.set()
        task.join(timeout=12)
    if hasattr(worker, 'enrollment_delivery'):
        stop, thread = worker.enrollment_delivery
        stop.set()
        thread.join(timeout=12)
