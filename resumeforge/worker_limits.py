"""Memory limits for short-lived, isolated document workers."""

import os
import sys
import threading
from contextlib import contextmanager


def _check_peak(resource, limit):
    # Darwin reports maximum resident memory in bytes. The high-water mark
    # also catches allocations released between samples.
    if resource.getrusage(resource.RUSAGE_SELF).ru_maxrss > limit:
        raise MemoryError("Document worker exceeded its memory budget")


def _watch_peak(resource, limit, done):
    while not done.wait(0.05):
        try:
            _check_peak(resource, limit)
        except (MemoryError, OSError):
            # Raising in this thread alone would let the parser continue.
            os._exit(3)


@contextmanager
def worker_memory(mebibytes: int):
    """Apply the platform policy before reading input and check before output."""
    if sys.platform == "win32":
        yield
        return

    import resource

    limit = mebibytes * 1024**2
    if sys.platform != "darwin":
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
        yield
        return

    # macOS cannot reliably set RLIMIT_AS. Use a resident-memory watchdog
    # and a final synchronous check even for jobs shorter than one interval.
    _check_peak(resource, limit)
    done = threading.Event()
    monitor = threading.Thread(target=_watch_peak, args=(resource, limit, done), daemon=True)
    monitor.start()
    try:
        yield
        _check_peak(resource, limit)
    finally:
        done.set()
        monitor.join()
