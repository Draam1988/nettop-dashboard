from __future__ import annotations

from enum import Enum, auto


class VpnState(Enum):
    ABSENT = auto()
    DETECTED = auto()
    ACTIVE = auto()
    DISCONNECTED = auto()


class VpnMonitor:
    """Monitors VPN presence via process traffic dominance."""

    DETECTED_TIMEOUT = 3.0   # seconds in DETECTED before → ACTIVE
    DROPOUT_TIMEOUT = 5.0    # seconds absent while ACTIVE/DETECTED before → DISCONNECTED
    DISCONNECTED_TIMEOUT = 3.0  # seconds in DISCONNECTED before → ABSENT

    def __init__(self, hint_name: str = "") -> None:
        self._hint_name = hint_name.lower()
        self.state: VpnState = VpnState.ABSENT
        self.vpn_process: str | None = None
        self.coverage: float = 0.0
        self.leak_bytes: float = 0.0

        self._session_start: float | None = None
        self._detected_at: float | None = None
        self._last_seen: float | None = None   # last tick where VPN was present
        self._disconnected_at: float | None = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def update(self, process_totals: dict[str, tuple[float, float]], now: float) -> None:
        vpn_name = self._find_vpn(process_totals)

        if vpn_name is not None:
            self._last_seen = now  # track last tick where VPN was present
            vpn_rx, vpn_tx = process_totals[vpn_name]
            vpn_total = vpn_rx + vpn_tx
            others_total = sum(rx + tx for name, (rx, tx) in process_totals.items() if name != vpn_name)

            self._update_stats(vpn_total, others_total)

            if self.state == VpnState.ABSENT or self.state == VpnState.DISCONNECTED:
                self._enter_detected(vpn_name, now)
            elif self.state == VpnState.DETECTED:
                self.vpn_process = vpn_name
                if now - self._detected_at >= self.DETECTED_TIMEOUT:  # type: ignore[operator]
                    self.state = VpnState.ACTIVE
            elif self.state == VpnState.ACTIVE:
                self.vpn_process = vpn_name
        else:
            self._handle_absence(now)

    def session_uptime(self, now: float) -> float:
        if self._session_start is None:
            return 0.0
        return now - self._session_start

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    # Common VPN-related process name substrings for auto-detection
    _VPN_NAME_PATTERNS = ("vpn", "wireguard", "wg0", "openvpn", "nordvpn",
                          "mullvad", "tunnel", "tun0", "ovpn", "expressvpn")

    def _find_vpn(self, process_totals: dict[str, tuple[float, float]]) -> str | None:
        if not process_totals:
            return None

        if self._hint_name:
            for name in process_totals:
                if self._hint_name in name.lower():
                    return name
            return None

        # Auto-detect step 1: match by well-known VPN process name patterns
        for name in process_totals:
            lower = name.lower()
            if any(pattern in lower for pattern in self._VPN_NAME_PATTERNS):
                return name

        # Auto-detect step 2: traffic dominance — find the unique process with
        # (rx+tx) >= 0.8 * sum_of_others_total. If multiple qualify, return None.
        totals = {name: rx + tx for name, (rx, tx) in process_totals.items()}
        grand_total = sum(totals.values())

        candidates = []
        for name, total in totals.items():
            others_total = grand_total - total
            if others_total > 0 and total >= 0.8 * others_total:
                candidates.append(name)

        if len(candidates) == 1:
            return candidates[0]

        return None

    def _update_stats(self, vpn_total: float, others_total: float) -> None:
        if others_total > 0:
            self.coverage = min(1.0, vpn_total / others_total)
        else:
            self.coverage = 1.0
        self.leak_bytes = max(0.0, others_total - vpn_total)

    def _enter_detected(self, vpn_name: str, now: float) -> None:
        self.state = VpnState.DETECTED
        self.vpn_process = vpn_name
        self._session_start = now
        self._detected_at = now
        self._last_seen = now
        self._disconnected_at = None
        self.coverage = 0.0
        self.leak_bytes = 0.0

    def _handle_absence(self, now: float) -> None:
        if self.state == VpnState.ACTIVE or self.state == VpnState.DETECTED:
            # Dropout measured from the last tick where VPN was present
            last_seen = self._last_seen if self._last_seen is not None else now
            if now - last_seen >= self.DROPOUT_TIMEOUT:
                self.state = VpnState.DISCONNECTED
                self._disconnected_at = now
        elif self.state == VpnState.DISCONNECTED:
            if self._disconnected_at is None:
                self._disconnected_at = now
            if now - self._disconnected_at >= self.DISCONNECTED_TIMEOUT:
                self._reset()
        # ABSENT: no-op

    def _reset(self) -> None:
        self.state = VpnState.ABSENT
        self.vpn_process = None
        self._session_start = None
        self._detected_at = None
        self._last_seen = None
        self._disconnected_at = None
        self.coverage = 0.0
        self.leak_bytes = 0.0
