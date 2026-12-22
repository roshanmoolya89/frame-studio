"""Per-job provider request counts shared by nested planning and review steps."""
from contextlib import contextmanager
from contextvars import ContextVar

_active = ContextVar("generation_metrics", default=None)


@contextmanager
def measure_requests(metrics):
    token = _active.set(metrics)
    try:
        yield
    finally:
        _active.reset(token)


def count_request(kind):
    metrics = _active.get()
    if metrics is not None:
        metrics[kind] = metrics.get(kind, 0) + 1
