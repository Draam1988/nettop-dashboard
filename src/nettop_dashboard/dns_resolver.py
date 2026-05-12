"""Background DNS resolver using lsof and reverse DNS lookups.

Runs ``lsof -i -n -P -F pn`` in a daemon thread every *refresh_interval*
seconds, extracts remote IP addresses per PID, and resolves them via
``socket.gethostbyaddr``.  Results are cached permanently for the session.
"""
from __future__ import annotations

import re
import socket
import subprocess
import threading
from typing import Optional

# IPs/hostnames to skip — loopback, wildcard, localhost
_SKIP_IPS: frozenset[str] = frozenset({"127.0.0.1", "::1", "*", "localhost"})

# Matches the remote address after '->' in lsof -F pn output.
# Handles both IPv4 (a.b.c.d:port) and IPv6 ([addr]:port) forms.
_IPV6_RE = re.compile(r"\[([^\]]+)\]")
_LSOF_CMD = ["lsof", "-i", "-n", "-P", "-F", "pn"]


def _extract_remote_ip(name_line: str) -> Optional[str]:
    """Return the remote IP from an lsof 'n' line, or None if it should be skipped."""
    if "->" not in name_line:
        return None

    remote = name_line.split("->", 1)[1]  # e.g. "8.8.8.8:53" or "[::1]:80"

    # IPv6 bracketed address
    m = _IPV6_RE.match(remote)
    if m:
        ip = m.group(1)
    else:
        # IPv4 or bare hostname: strip port
        ip = remote.rsplit(":", 1)[0]

    if ip in _SKIP_IPS:
        return None
    return ip


class DnsResolver:
    """Resolves remote hostnames for PIDs in the background.

    Parameters
    ----------
    refresh_interval:
        Seconds between lsof sweeps (default 5.0).
    """

    def __init__(self, refresh_interval: float = 5.0) -> None:
        self._refresh_interval = refresh_interval

        # pid → best hostname (or first resolved IP's hostname)
        self._cache: dict[int, str] = {}
        # ip → hostname — avoids redundant gethostbyaddr calls
        self._ip_cache: dict[str, str] = {}

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def start(self) -> "DnsResolver":
        """Start the background refresh thread (no-op if already running)."""
        if self._thread is not None and self._thread.is_alive():
            return self
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="dns-resolver")
        self._thread.start()
        return self

    def stop(self) -> None:
        """Stop the background thread.  Safe to call multiple times."""
        self._stop_event.set()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def get(self, pid: int) -> str:
        """Return the cached hostname for *pid*, or ``'…'`` if not yet resolved."""
        with self._lock:
            return self._cache.get(pid, "…")

    # ------------------------------------------------------------------
    # Context manager
    # ------------------------------------------------------------------

    def __enter__(self) -> "DnsResolver":
        self.start()
        return self

    def __exit__(self, *_) -> None:
        self.stop()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _loop(self) -> None:
        """Thread target: refresh periodically until stopped."""
        while not self._stop_event.is_set():
            self._refresh()
            self._stop_event.wait(timeout=self._refresh_interval)

    def _refresh(self) -> None:
        """Run lsof once, parse output, resolve new IPs, update cache."""
        try:
            result = subprocess.run(
                _LSOF_CMD,
                capture_output=True,
                text=True,
                timeout=10,
            )
        except Exception:
            return  # lsof unavailable or timed out — silently ignore

        current_pid: Optional[int] = None
        pid_ips: dict[int, list[str]] = {}

        for raw_line in result.stdout.splitlines():
            if not raw_line:
                continue
            prefix, value = raw_line[0], raw_line[1:]
            if prefix == "p":
                try:
                    current_pid = int(value)
                    pid_ips.setdefault(current_pid, [])
                except ValueError:
                    current_pid = None
            elif prefix == "n" and current_pid is not None:
                ip = _extract_remote_ip(value)
                if ip:
                    pid_ips[current_pid].append(ip)

        # Resolve new IPs and update caches
        for pid, ips in pid_ips.items():
            for ip in ips:
                hostname = self._resolve_ip(ip)
                if hostname:
                    with self._lock:
                        # Only store first successfully-resolved hostname per PID
                        self._cache.setdefault(pid, hostname)
                    break  # one hostname per PID is enough

    def _resolve_ip(self, ip: str) -> Optional[str]:
        """Return hostname for *ip* (cached).  Returns None on failure."""
        if ip in self._ip_cache:
            return self._ip_cache[ip]
        try:
            hostname, _, _ = socket.gethostbyaddr(ip)
            self._ip_cache[ip] = hostname
            return hostname
        except Exception:
            # Store negative result so we don't retry this IP
            self._ip_cache[ip] = ""
            return None
