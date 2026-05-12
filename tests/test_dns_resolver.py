"""Tests for DnsResolver — all subprocess and socket calls are mocked."""
import threading
import time
from unittest.mock import MagicMock, patch

import pytest

from nettop_dashboard.dns_resolver import DnsResolver


def test_get_returns_ellipsis_before_resolved():
    """get() returns '…' for any PID before the resolver has populated the cache."""
    resolver = DnsResolver()
    assert resolver.get(1234) == "…"
    assert resolver.get(0) == "…"


def test_get_returns_cached_hostname():
    """If _cache already has an entry for a pid, get() returns it immediately."""
    resolver = DnsResolver()
    resolver._cache[42] = "example.com"
    assert resolver.get(42) == "example.com"


def test_stop_is_idempotent():
    """stop() can be called multiple times (including before start()) without raising."""
    resolver = DnsResolver()
    resolver.stop()
    resolver.stop()  # second call must not raise


def test_start_twice_is_noop():
    """Calling start() a second time must not spawn a second thread."""
    resolver = DnsResolver(refresh_interval=60.0)
    try:
        resolver.start()
        thread_after_first = resolver._thread
        resolver.start()
        # The thread object must be the same instance — no new thread was created.
        assert resolver._thread is thread_after_first
    finally:
        resolver.stop()


def test_context_manager():
    """DnsResolver works as a context manager; get() returns '…' for unknown pid."""
    with DnsResolver(refresh_interval=60.0) as r:
        assert r.get(0) == "…"


# ---------------------------------------------------------------------------
# Integration-style: verify lsof parsing + reverse DNS with mocked syscalls
# ---------------------------------------------------------------------------

LSOF_OUTPUT = """\
p1001
n192.168.1.1:12345->8.8.8.8:53
p1002
n127.0.0.1:5000->127.0.0.1:5001
n10.0.0.1:8080->[2001:db8::1]:443
p1003
n*:80
"""


def test_lsof_parsing_resolves_remote_ips(monkeypatch):
    """
    Given mock lsof output, the resolver should:
    - parse remote IPs (after '->') for each PID
    - skip loopback / wildcard addresses
    - perform reverse DNS and store results in _cache
    """
    resolved_event = threading.Event()

    # We'll track how many times gethostbyaddr is called
    gethostbyaddr_calls = []

    def fake_gethostbyaddr(ip):
        gethostbyaddr_calls.append(ip)
        if ip == "8.8.8.8":
            resolved_event.set()
            return ("dns.google", [], ["8.8.8.8"])
        if ip == "2001:db8::1":
            return ("ipv6.example.com", [], ["2001:db8::1"])
        raise OSError("not resolvable")

    mock_result = MagicMock()
    mock_result.stdout = LSOF_OUTPUT
    mock_result.returncode = 0

    with patch("nettop_dashboard.dns_resolver.subprocess.run", return_value=mock_result) as mock_run, \
         patch("nettop_dashboard.dns_resolver.socket.gethostbyaddr", side_effect=fake_gethostbyaddr):

        resolver = DnsResolver(refresh_interval=60.0)
        # Directly call the internal refresh to avoid timing issues in tests
        resolver._refresh()

    # PID 1001 should have 8.8.8.8 resolved to "dns.google"
    assert resolver._cache.get(1001) == "dns.google"
    # PID 1002 has a loopback line first, then 10.0.0.1->ipv6; the IPv6 remote resolves
    assert resolver._cache.get(1002) == "ipv6.example.com"
    # Wildcard PID 1003 should also be absent
    assert resolver.get(1003) == "…"


def test_lsof_failure_is_silent(monkeypatch):
    """If subprocess.run raises an exception, _refresh() must not propagate it."""
    with patch("nettop_dashboard.dns_resolver.subprocess.run", side_effect=OSError("no lsof")):
        resolver = DnsResolver(refresh_interval=60.0)
        resolver._refresh()  # must not raise
        assert resolver.get(9999) == "…"


def test_cache_is_not_reinvalidated():
    """Once an IP is resolved, it is not looked up again on the next refresh."""
    mock_result = MagicMock()
    mock_result.stdout = "p100\nn192.0.2.1:1234->1.1.1.1:443\n"
    mock_result.returncode = 0

    call_count = {"n": 0}

    def counting_gethostbyaddr(ip):
        call_count["n"] += 1
        return ("one.one.one.one", [], [ip])

    with patch("nettop_dashboard.dns_resolver.subprocess.run", return_value=mock_result), \
         patch("nettop_dashboard.dns_resolver.socket.gethostbyaddr", side_effect=counting_gethostbyaddr):

        resolver = DnsResolver(refresh_interval=60.0)
        resolver._refresh()
        first_count = call_count["n"]
        resolver._refresh()  # second refresh — same IP already in _ip_cache
        second_count = call_count["n"]

    assert first_count == 1
    assert second_count == first_count  # no additional lookup
