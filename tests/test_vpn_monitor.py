from nettop_dashboard.vpn_monitor import VpnMonitor, VpnState


def test_initial_state_is_absent():
    monitor = VpnMonitor()
    assert monitor.state == VpnState.ABSENT
    assert monitor.vpn_process is None
    assert monitor.coverage == 0.0
    assert monitor.leak_bytes == 0.0


def test_detects_vpn_when_dominant():
    # vpn process has >= 80% of others' total traffic
    monitor = VpnMonitor()
    # others_total = 100, vpn = 100 (100% >= 80%)
    monitor.update({"vpn": (80.0, 20.0), "other": (10.0, 10.0)}, now=0.0)
    assert monitor.state == VpnState.DETECTED
    assert monitor.vpn_process == "vpn"


def test_no_vpn_when_no_dominant_process():
    # Two equal processes, neither has >= 80% of the other's traffic
    monitor = VpnMonitor()
    monitor.update({"proc_a": (50.0, 50.0), "proc_b": (50.0, 50.0)}, now=0.0)
    assert monitor.state == VpnState.ABSENT
    assert monitor.vpn_process is None


def test_transitions_detected_to_active_after_3s():
    monitor = VpnMonitor()
    monitor.update({"vpn": (80.0, 20.0), "other": (10.0, 10.0)}, now=0.0)
    assert monitor.state == VpnState.DETECTED

    # Still DETECTED at 2.9s
    monitor.update({"vpn": (80.0, 20.0), "other": (10.0, 10.0)}, now=2.9)
    assert monitor.state == VpnState.DETECTED

    # Transitions to ACTIVE at 3s
    monitor.update({"vpn": (80.0, 20.0), "other": (10.0, 10.0)}, now=3.0)
    assert monitor.state == VpnState.ACTIVE


def test_coverage_calculation():
    monitor = VpnMonitor()
    # vpn total = 100, others total = 200 -> coverage = 100/200 = 0.5
    monitor.update({"vpn": (80.0, 20.0), "other1": (100.0, 50.0), "other2": (30.0, 20.0)}, now=0.0)
    monitor.update({"vpn": (80.0, 20.0), "other1": (100.0, 50.0), "other2": (30.0, 20.0)}, now=4.0)
    assert monitor.state == VpnState.ACTIVE
    # vpn_total = 100, others_total = 200, coverage = 0.5
    assert abs(monitor.coverage - 0.5) < 0.01


def test_leak_bytes_when_vpn_less_than_others():
    monitor = VpnMonitor()
    # vpn_total = 100, others_total = 200 -> leak = 200 - 100 = 100
    monitor.update({"vpn": (80.0, 20.0), "other1": (100.0, 50.0), "other2": (30.0, 20.0)}, now=0.0)
    monitor.update({"vpn": (80.0, 20.0), "other1": (100.0, 50.0), "other2": (30.0, 20.0)}, now=4.0)
    assert monitor.state == VpnState.ACTIVE
    assert abs(monitor.leak_bytes - 100.0) < 0.01


def test_hint_name_overrides_autodetect():
    monitor = VpnMonitor(hint_name="tunnel")
    # "mytunnel" contains "tunnel" -> selected as VPN even without 80% dominance
    monitor.update({"mytunnel": (30.0, 20.0), "other": (100.0, 100.0)}, now=0.0)
    assert monitor.state == VpnState.DETECTED
    assert monitor.vpn_process == "mytunnel"


def test_vpn_disconnected_after_5s_absence():
    monitor = VpnMonitor()
    # Bring to ACTIVE
    monitor.update({"vpn": (80.0, 20.0), "other": (10.0, 10.0)}, now=0.0)
    monitor.update({"vpn": (80.0, 20.0), "other": (10.0, 10.0)}, now=3.0)
    assert monitor.state == VpnState.ACTIVE

    # VPN disappears - still ACTIVE after 4.9s absence
    monitor.update({"other": (10.0, 10.0)}, now=7.9)
    assert monitor.state == VpnState.ACTIVE

    # After 5s absence -> DISCONNECTED
    monitor.update({"other": (10.0, 10.0)}, now=8.0)
    assert monitor.state == VpnState.DISCONNECTED


def test_absent_after_3s_disconnected():
    monitor = VpnMonitor()
    # Bring to ACTIVE
    monitor.update({"vpn": (80.0, 20.0), "other": (10.0, 10.0)}, now=0.0)
    monitor.update({"vpn": (80.0, 20.0), "other": (10.0, 10.0)}, now=3.0)
    assert monitor.state == VpnState.ACTIVE

    # VPN disappears for 5s -> DISCONNECTED
    monitor.update({"other": (10.0, 10.0)}, now=8.0)
    assert monitor.state == VpnState.DISCONNECTED

    # Still DISCONNECTED at 2.9s
    monitor.update({"other": (10.0, 10.0)}, now=10.9)
    assert monitor.state == VpnState.DISCONNECTED

    # After 3s in DISCONNECTED -> ABSENT (stats reset)
    monitor.update({"other": (10.0, 10.0)}, now=11.0)
    assert monitor.state == VpnState.ABSENT
    assert monitor.vpn_process is None
    assert monitor.coverage == 0.0
    assert monitor.leak_bytes == 0.0
