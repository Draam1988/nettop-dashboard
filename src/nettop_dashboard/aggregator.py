from __future__ import annotations

from dataclasses import dataclass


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


class Aggregator:
    def __init__(
        self,
        ttl_seconds: float = 10.0,
        rate_stale_seconds: float = 2.5,
        min_session_bytes: int = 1024,
    ) -> None:
        self.ttl_seconds = float(ttl_seconds)
        self.rate_stale_seconds = float(rate_stale_seconds)
        self.min_session_bytes = int(min_session_bytes)
        self._states: dict[tuple[str, int], _ProcessState] = {}

    def apply(self, samples: list[Sample], now: float) -> None:
        seen: set[tuple[str, int]] = set()

        for sample in samples:
            key = (sample.process, sample.pid)
            seen.add(key)

            state = self._states.get(key)
            if state is None:
                # Inherit session counters from silent predecessors with the same
                # process name (e.g. VPN reconnected with a new PID).
                inherited_rx = 0.0
                inherited_tx = 0.0
                old_keys = [
                    k for k, s in self._states.items()
                    if s.process == sample.process
                    and k != key
                    and s.down_bps == 0.0
                    and s.up_bps == 0.0
                ]
                for old_key in old_keys:
                    old = self._states.pop(old_key)
                    inherited_rx += old.session_rx
                    inherited_tx += old.session_tx

                state = _ProcessState(
                    process=sample.process,
                    pid=sample.pid,
                    last_rx=sample.rx_bytes,
                    last_tx=sample.tx_bytes,
                    last_seen=now,
                    last_ts=now,
                    session_rx=inherited_rx,
                    session_tx=inherited_tx,
                )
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

        self._cleanup(now)
        for key, state in self._states.items():
            if key not in seen:
                if now - state.last_seen >= self.rate_stale_seconds:
                    state.down_bps = 0.0
                    state.up_bps = 0.0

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

    def _cleanup(self, now: float) -> None:
        stale = [
            key
            for key, state in self._states.items()
            if (now - state.last_seen > self.ttl_seconds)
            and ((state.session_rx + state.session_tx) < self.min_session_bytes)
        ]
        for key in stale:
            del self._states[key]
