import sys
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from resumeforge import worker_limits


@pytest.fixture
def limits(monkeypatch):
    # Emulate Darwin without RLIMIT_AS even on hosts with a different resource API.
    fake = SimpleNamespace(RUSAGE_SELF=0, getrusage=Mock(), setrlimit=Mock())
    monkeypatch.setitem(sys.modules, "resource", fake)
    monkeypatch.setattr(worker_limits, "sys", SimpleNamespace(platform="darwin"))
    return fake


def test_darwin_checks_short_jobs_before_return(limits):
    usage = SimpleNamespace(ru_maxrss=512 * 1024**2)
    limits.getrusage.return_value = usage
    with pytest.raises(MemoryError, match="budget"), worker_limits.worker_memory(512):
        usage.ru_maxrss += 1
    limits.setrlimit.assert_not_called()


def test_darwin_refuses_over_budget_before_read(limits):
    limits.getrusage.return_value = SimpleNamespace(ru_maxrss=769 * 1024**2)
    with pytest.raises(MemoryError, match="budget"), worker_limits.worker_memory(768):
        pytest.fail("The worker must not read input when over budget")


def test_darwin_watchdog_stops_worker_between_checks(limits, monkeypatch):
    limits.getrusage.return_value = SimpleNamespace(ru_maxrss=1025)
    exit_process = Mock()
    monkeypatch.setattr(worker_limits, "os", SimpleNamespace(_exit=exit_process))
    done = Mock()
    done.wait.side_effect = [False, True]
    worker_limits._watch_peak(limits, 1024, done)
    exit_process.assert_called_once_with(3)


def test_linux_hard_limit_and_setup_failure(limits, monkeypatch):
    monkeypatch.setattr(worker_limits.sys, "platform", "linux")
    limits.RLIMIT_AS = 9
    with worker_limits.worker_memory(512):
        limits.setrlimit.assert_called_once_with(9, (512 * 1024**2,) * 2)
    limits.setrlimit.side_effect = OSError("limit denied")
    with pytest.raises(OSError, match="denied"), worker_limits.worker_memory(768):
        pytest.fail("The worker must stop on a failed limit")


def test_windows_does_not_require_resource(limits, monkeypatch):
    monkeypatch.setattr(worker_limits.sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "resource", None)
    with worker_limits.worker_memory(512):
        limits.setrlimit.assert_not_called()
