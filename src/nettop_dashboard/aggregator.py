from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field


@dataclass(slots=True)
class Sample:
    process: str
    pid: int
    rx_bytes: int
    tx_bytes: int


@dataclass(slots=True)
class ProcessRow:
    process: str
    pid: int
    down_bps: float
    up_bps: float
    now_bps: float
    session_rx: float
    session_tx: float
    session_total: float
    trend: list[float]


@dataclass(slots=True)
class _ProcessState:
    process: str
    pid: int
    last_rx: int
    last_tx: int
    last_seen: float
    last_ts: float
    down_bps: float = 0.0
    up_bps: float = 0.0
    session_rx: float = 0.0
    session_tx: float = 0.0
    trend: deque[float] = field(default_factory=lambda: deque(maxlen=60))


class Aggregator:
    def __init__(
        self,
        ttl_seconds: float = 10.0,
        trend_points: int = 60,
        rate_stale_seconds: float = 2.5,
        min_session_bytes: int = 1024,
    ) -> None:
        self.ttl_seconds = float(ttl_seconds)
        self.trend_points = int(trend_points)
        self.rate_stale_seconds = float(rate_stale_seconds)
        self.min_session_bytes = int(min_session_bytes)
        self._states: dict[tuple[str, int], _ProcessState] = {}
        self._tunnel_tokens = (
            "tunnel",
            "tun",
            "vpn",
            "wireguard",
            "outline",
            "amnezia",
            "openvpn",
            "tailscale",
            "warp",
        )

    def apply(self, samples: list[Sample], now: float) -> None:
        seen: set[tuple[str, int]] = set()

        for sample in samples:
            key = (sample.process, sample.pid)
            seen.add(key)

            state = self._states.get(key)
            if state is None:
                state = _ProcessState(
                    process=sample.process,
                    pid=sample.pid,
                    last_rx=sample.rx_bytes,
                    last_tx=sample.tx_bytes,
                    last_seen=now,
                    last_ts=now,
                    trend=deque(maxlen=self.trend_points),
                )
                state.trend.append(0.0)
                self._states[key] = state
                continue

            dt = max(now - state.last_ts, 1e-6)
            delta_rx = max(0, sample.rx_bytes - state.last_rx)
            delta_tx = max(0, sample.tx_bytes - state.last_tx)

            state.down_bps = delta_rx / dt
            state.up_bps = delta_tx / dt
            state.session_rx += delta_rx
            state.session_tx += delta_tx
            state.last_rx = sample.rx_bytes
            state.last_tx = sample.tx_bytes
            state.last_seen = now
            state.last_ts = now
            state.trend.append(state.down_bps + state.up_bps)

        self._cleanup(now)
        for key, state in self._states.items():
            if key not in seen:
                silence = now - state.last_seen
                if silence >= self.rate_stale_seconds:
                    state.down_bps = 0.0
                    state.up_bps = 0.0
                    state.trend.append(0.0)

    def reset_session(self) -> None:
        for state in self._states.values():
            state.session_rx = 0.0
            state.session_tx = 0.0

    def rows(self) -> list[ProcessRow]:
        rows = [
            ProcessRow(
                process=s.process,
                pid=s.pid,
                down_bps=s.down_bps,
                up_bps=s.up_bps,
                now_bps=s.down_bps + s.up_bps,
                session_rx=s.session_rx,
                session_tx=s.session_tx,
                session_total=s.session_rx + s.session_tx,
                trend=list(s.trend),
            )
            for s in self._states.values()
            if (s.session_rx + s.session_tx) >= self.min_session_bytes
        ]

        rows.sort(key=lambda r: r.session_total, reverse=True)
        return rows

    def totals(self) -> tuple[float, float, float]:
        rx = sum(s.session_rx for s in self._states.values())
        tx = sum(s.session_tx for s in self._states.values())
        return rx, tx, rx + tx

    def tunnel_totals(self) -> tuple[float, float, float]:
        rx = 0.0
        tx = 0.0
        for state in self._states.values():
            name = state.process.lower()
            if any(token in name for token in self._tunnel_tokens):
                rx += state.session_rx
                tx += state.session_tx
        return rx, tx, rx + tx

    def _cleanup(self, now: float) -> None:
        stale = [
            key
            for key, state in self._states.items()
            if (now - state.last_seen > self.ttl_seconds)
            and ((state.session_rx + state.session_tx) < self.min_session_bytes)
        ]
        for key in stale:
            del self._states[key]
